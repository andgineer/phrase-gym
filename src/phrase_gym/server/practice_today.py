from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.strict_model import StrictModel
from phrase_gym.server.allowance import daily_progress
from phrase_gym.server.freshness import coach_pending, fresh_until
from phrase_gym.server.lesson_membership import require_lesson
from phrase_gym.server.practice_selection import due_phrases, new_phrases, waiting_phrases
from phrase_gym.server.practice_state import finished_message
from phrase_gym.server.practice_views import load_view
from phrase_gym.server.records import ViewRecord
from phrase_gym.server.scheduling import learning_day, learning_zone
from phrase_gym.server.settings_store import read_settings
from phrase_gym.server.storage import Database


class PracticeToday(StrictModel):
    learning_date: str
    due_count: int
    new_count: int
    extra_available: bool
    message: str
    fresh_until: str
    coach_pending: int


class TodayPractice:
    def __init__(self, database: Database, clock: Callable[[], datetime] | None = None):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))

    def read(self, language: LearningLanguage, lesson_id: str | None) -> PracticeToday:
        now = self.clock()
        with self.database.snapshot() as connection:
            require_lesson(connection, lesson_id, language)
            zone = learning_zone(connection)
            day = learning_day(zone, now)
            current = load_view(connection, language)
            view = ViewRecord(
                language=language,
                traversal_id="",
                learning_date=day,
                origin="daily",
                lesson_id=lesson_id,
                skipped_json="[]",
                awaiting_json="[]",
                phrase_id=None,
                sentence_id=None,
                view_token=None,
                kind=None,
                stage=None,
                practice=0,
                revealed=0,
                puzzle_index=None,
                hint_index=None,
                easier_index=None,
                easier_hint_index=None,
            )
            if current is not None and current.learning_date == day:
                view = replace(current, lesson_id=lesson_id)
                if not current.phrase_id or current.practice:
                    # Start opens a fresh traversal unless it has a regular card to resume.
                    view = replace(view, skipped_json="[]", awaiting_json="[]")
            progress = daily_progress(connection, day, language)
            # Daily resumes its regular card before drawing, even after a lesson/limit change.
            resumed = view.phrase_id if not view.practice else None
            due, new = waiting_phrases(connection, view, now, zone, resumed)
            # Extra starts a new traversal, so its availability ignores the current skipped IDs.
            extra_view = replace(view, skipped_json="[]")
            settings = read_settings(connection)
            extra_due = due_phrases(connection, extra_view, now, zone)
            extra_new = new_phrases(connection, extra_view)
            extra_available = bool(
                (settings.daily_due_limit and extra_due)
                or (settings.daily_new_limit and extra_new),
            )
            return PracticeToday(
                learning_date=day,
                due_count=due.count,
                new_count=new.count,
                extra_available=extra_available,
                message=finished_message(connection, view, now, zone, progress),
                fresh_until=fresh_until(connection, now, zone, language),
                coach_pending=coach_pending(connection),
            )
