from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.search_terms import query_terms, word_prefix_filter
from phrase_gym.server.contracts import LessonChoice, LessonPage
from phrase_gym.server.lesson_contracts import LessonOption
from phrase_gym.server.phrase_counts import SCHEDULE_COLUMNS, schedule_summary
from phrase_gym.server.records import LessonRecord, LessonScheduleRecord, fetch_all, fetch_one
from phrase_gym.server.scheduling import learning_zone
from phrase_gym.server.storage import Database


class LessonChoices:
    def __init__(self, database: Database, clock: Callable[[], datetime] | None = None):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))

    def destinations(self, language: LearningLanguage) -> list[LessonOption]:
        with self.database.read() as connection:
            return [
                LessonOption(**dict(row))
                for row in connection.execute(
                    "SELECT id, title, source_label FROM lessons "
                    "JOIN lesson_languages ON lesson_id=id WHERE language=? "
                    "ORDER BY created_at DESC, lessons.rowid DESC",
                    (language,),
                )
            ]

    def page(
        self,
        language: LearningLanguage,
        query: str,
        lesson_id: str | None,
        offset: int,
        limit: int,
    ) -> LessonPage:
        clause, parameters = word_prefix_filter("search_text", query_terms(query))
        now = self.clock()
        with self.database.snapshot() as connection:
            zone = learning_zone(connection)
            lessons = fetch_all(
                connection,
                LessonRecord,
                f"SELECT lessons.* FROM lessons JOIN lesson_languages ON lesson_id=id "  # noqa: S608
                f"WHERE {clause} AND language=? "
                "ORDER BY created_at, position, title, id LIMIT ? OFFSET ?",
                (*parameters, language, limit + 1, offset),
            )
            selected = (
                fetch_one(
                    connection,
                    LessonRecord,
                    "SELECT lessons.* FROM lessons JOIN lesson_languages ON lesson_id=id "
                    "WHERE id=? AND language=?",
                    (lesson_id, language),
                )
                if lesson_id
                else None
            )
            phrases = fetch_all(
                connection,
                LessonScheduleRecord,
                f"SELECT lesson_id, {SCHEDULE_COLUMNS} FROM phrases WHERE language=?",  # noqa: S608
                (language,),
            )
            by_lesson: dict[str, list[LessonScheduleRecord]] = {}
            for row in phrases:
                by_lesson.setdefault(row.lesson_id, []).append(row)

            def choice(lesson: LessonRecord) -> LessonChoice:
                counts = schedule_summary(zone, by_lesson.get(lesson.id, []), now)
                return LessonChoice(
                    id=lesson.id,
                    title=lesson.title,
                    source_label=lesson.source_label,
                    **counts.model_dump(),
                )

            return LessonPage(
                items=[choice(lesson) for lesson in lessons[:limit]],
                next_offset=offset + limit if len(lessons) > limit else None,
                all_lessons=schedule_summary(zone, phrases, now),
                selected=choice(selected) if selected else None,
            )
