import random
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from phrase_gym.server.contracts import DeletionResult
from phrase_gym.server.file_cleanup import FileCleanup
from phrase_gym.server.practice_selection import keep_begun_phrases
from phrase_gym.server.practice_views import clear_phrase, load_view
from phrase_gym.server.scheduling import learning_day, learning_zone
from phrase_gym.server.sentences import phrase_sentences
from phrase_gym.server.storage import Database


def remove_phrase(
    connection: sqlite3.Connection,
    data_dir: Path,
    phrase: sqlite3.Row,
    now: datetime,
    zone: ZoneInfo,
) -> bool:
    """Removes the phrase and tells whether today's session lost its open card."""
    phrase_id = phrase["id"]
    # Takes live only in the phrase's own folder, which cleanup removes as a whole.
    directory = data_dir / "recordings" / phrase_id
    instant = now.isoformat()
    references = [item.reference_path for item in phrase_sentences(connection, phrase_id)]
    paths = [*references, str(directory)]
    connection.executemany(
        "INSERT OR IGNORE INTO cleanup_paths (path, phrase_id, recorded_at) VALUES (?,?,?)",
        [(path, phrase_id, instant) for path in paths],
    )
    connection.execute("DELETE FROM recordings WHERE phrase_id=?", (phrase_id,))
    view = load_view(connection, phrase["language"])
    unfinished = False
    if view and view.phrase_id == phrase_id:
        unfinished = not view.practice and view.learning_date == learning_day(zone, now)
        clear_phrase(connection, view.language)
    # Completed practice keeps its wording snapshot; the log's phrase reference is nulled.
    connection.execute("DELETE FROM phrases WHERE id=?", (phrase_id,))
    connection.execute(
        "INSERT INTO deleted_phrases (id, deleted_at) VALUES (?, ?)",
        (phrase_id, instant),
    )
    return unfinished


class PhraseDeletion:
    def __init__(
        self,
        database: Database,
        cleanup: FileCleanup,
        clock: Callable[[], datetime] | None = None,
        rng: random.Random | None = None,
    ):
        self.database = database
        self.cleanup = cleanup
        self.clock = clock or (lambda: datetime.now(UTC))
        self.rng = rng or random.Random()  # noqa: S311

    def delete(self, phrase_id: str) -> DeletionResult | None:
        text = self.commit(phrase_id)
        if text is None:
            return None
        return DeletionResult(deleted_text=text, cleanup=self.cleanup.retry())

    def commit(self, phrase_id: str) -> str | None:
        with self.database.write() as connection:
            phrase = connection.execute(
                "SELECT id, target, language FROM phrases WHERE id=?",
                (phrase_id,),
            ).fetchone()
            if phrase is None:
                return None
            now = self.clock()
            zone = learning_zone(connection)
            if remove_phrase(connection, self.database.data_dir, phrase, now, zone):
                keep_begun_phrases(connection, now, zone, phrase["language"], self.rng)
            return phrase["target"]
