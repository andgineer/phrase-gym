import json
import sqlite3
from contextvars import ContextVar
from uuid import uuid4

_KEY = "library_changes"
# A browser further behind than this only reads its lists again.
_REMEMBERED = 50

# The browser whose request is being served; other programs do not name themselves.
changed_by: ContextVar[str] = ContextVar("changed_by", default="")


def _changes(connection: sqlite3.Connection) -> list[tuple[str, str]]:
    row = connection.execute("SELECT value FROM meta WHERE key=?", (_KEY,)).fetchone()
    return [(mark, browser) for mark, browser in json.loads(row[0])] if row else []


def record_change(connection: sqlite3.Connection) -> None:
    # Random, so that a restored library never repeats the mark of a change it has lost.
    changes = [*_changes(connection), (uuid4().hex, changed_by.get())][-_REMEMBERED:]
    connection.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
        (_KEY, json.dumps(changes)),
    )


def start_record(connection: sqlite3.Connection) -> None:
    if not _changes(connection):
        record_change(connection)


def changes_since(connection: sqlite3.Connection, known: str, browser: str) -> tuple[str, bool]:
    """The library's current mark, and whether anyone but this browser changed it since."""
    changes = _changes(connection)
    marks = [mark for mark, _ in changes]
    if known not in marks:
        return marks[-1], True
    later = changes[marks.index(known) + 1 :]
    return marks[-1], any(not browser or writer != browser for _, writer in later)
