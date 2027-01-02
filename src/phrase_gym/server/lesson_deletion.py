import hashlib
import json
import random
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.deletion import remove_phrase
from phrase_gym.server.file_cleanup import FileCleanup
from phrase_gym.server.lesson_contracts import (
    LessonDeletionPreview,
    LessonDeletionResult,
    LessonPhraseCount,
)
from phrase_gym.server.practice_selection import keep_begun_phrases
from phrase_gym.server.scheduling import learning_zone
from phrase_gym.server.storage import Database


class LessonDeletion:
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

    def delete(
        self,
        lesson_id: str,
        confirmation: str | None,
    ) -> LessonDeletionPreview | LessonDeletionResult | None:
        with self.database.write() as connection:
            lesson = connection.execute(
                "SELECT title FROM lessons WHERE id=?",
                (lesson_id,),
            ).fetchone()
            if lesson is None:
                return None
            title = lesson["title"]
            phrases = connection.execute(
                "SELECT id, language FROM phrases WHERE lesson_id=? ORDER BY id",
                (lesson_id,),
            ).fetchall()
            phrase_ids = [phrase["id"] for phrase in phrases]
            # Counts alone would miss a new arrival replacing a phrase that moved away.
            expected = hashlib.sha256(json.dumps(phrase_ids).encode()).hexdigest()
            if phrase_ids and confirmation != expected:
                counts: Counter[LearningLanguage] = Counter(
                    phrase["language"] for phrase in phrases
                )
                return LessonDeletionPreview(
                    title=title,
                    counts=[
                        LessonPhraseCount(language=language, count=counts[language])
                        for (language,) in connection.execute(
                            "SELECT language FROM lesson_languages WHERE lesson_id=? "
                            "ORDER BY language",
                            (lesson_id,),
                        )
                    ],
                    confirmation=expected,
                )
            now = self.clock()
            zone = learning_zone(connection)
            data_dir = self.database.data_dir
            removed = [remove_phrase(connection, data_dir, phrase, now, zone) for phrase in phrases]
            connection.execute(
                "UPDATE current_view SET lesson_id=NULL WHERE lesson_id=?",
                (lesson_id,),
            )
            for phrase, outcome in zip(phrases, removed, strict=True):
                if outcome.unfinished:
                    keep_begun_phrases(connection, now, zone, phrase["language"], self.rng)
            connection.execute("DELETE FROM lessons WHERE id=?", (lesson_id,))
        return LessonDeletionResult(
            title=title,
            phrase_ids=phrase_ids,
            reference_urls=[url for outcome in removed for url in outcome.reference_urls],
            cleanup=self.cleanup.retry(),
        )
