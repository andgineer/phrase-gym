import random
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

from phrase_gym.server.contracts import DeletionResult
from phrase_gym.server.file_cleanup import FileCleanup
from phrase_gym.server.practice_selection import keep_begun_phrases
from phrase_gym.server.practice_views import clear_phrase, load_view
from phrase_gym.server.scheduling import learning_day, learning_zone
from phrase_gym.server.sentences import phrase_sentences, reference_url
from phrase_gym.server.storage import Database


class RemovedPhrase(NamedTuple):
    reference_urls: list[str]
    # Whether today's session lost its open card.
    unfinished: bool


def remove_phrase(
    connection: sqlite3.Connection,
    data_dir: Path,
    phrase: sqlite3.Row,
    now: datetime,
    zone: ZoneInfo,
) -> RemovedPhrase:
    phrase_id = phrase["id"]
    # Takes live only in the phrase's own folder, which cleanup removes as a whole.
    directory = data_dir / "recordings" / phrase_id
    instant = now.isoformat()
    sentences = phrase_sentences(connection, phrase_id)
    paths = [*(sentence.reference_path for sentence in sentences), str(directory)]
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
    return RemovedPhrase([reference_url(sentence) for sentence in sentences], unfinished)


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
        committed = self.commit(phrase_id)
        if committed is None:
            return None
        text, reference_urls = committed
        return DeletionResult(
            deleted_text=text,
            reference_urls=reference_urls,
            cleanup=self.cleanup.retry(),
        )

    def commit(self, phrase_id: str) -> tuple[str, list[str]] | None:
        with self.database.write() as connection:
            phrase = connection.execute(
                "SELECT id, target, language FROM phrases WHERE id=?",
                (phrase_id,),
            ).fetchone()
            if phrase is None:
                return None
            now = self.clock()
            zone = learning_zone(connection)
            removed = remove_phrase(connection, self.database.data_dir, phrase, now, zone)
            if removed.unfinished:
                keep_begun_phrases(connection, now, zone, phrase["language"], self.rng)
            return phrase["target"], removed.reference_urls
