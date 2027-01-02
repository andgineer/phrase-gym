import json
import random
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.allowance import daily_progress
from phrase_gym.server.appearance import Appearance, remember_recall, show_phrase
from phrase_gym.server.completion_contracts import (
    CompletionResult,
    EntryCounts,
    GradeSkippedResult,
)
from phrase_gym.server.grading import apply_rating, log_grade
from phrase_gym.server.learning_steps import FOLLOWING, finish_step, is_rehearsal
from phrase_gym.server.practice_contracts import (
    CompletionReceipt,
    CompletionRequest,
    GradeSkippedRequest,
    Outcome,
    PracticeState,
    Rating,
)
from phrase_gym.server.practice_facts import practice_facts
from phrase_gym.server.practice_selection import advance
from phrase_gym.server.practice_state import practice_state
from phrase_gym.server.practice_today import practice_today
from phrase_gym.server.practice_views import (
    PracticeConflictError,
    StaleViewError,
    clear_phrase,
    load_view,
    require_view,
    view_mode,
    view_phrase,
)
from phrase_gym.server.records import ShownPhraseRecord, ViewRecord, fetch_one
from phrase_gym.server.scheduling import learning_day, learning_zone
from phrase_gym.server.storage import Database


def _pass_card(connection: sqlite3.Connection, view: ViewRecord, phrase_id: str) -> None:
    if not view.practice:
        passed = json.loads(view.skipped_json)
        connection.execute(
            "UPDATE current_view SET skipped_json=? WHERE language=?",
            (json.dumps([*passed, phrase_id]), view.language),
        )


def _await_recall(connection: sqlite3.Connection, view: ViewRecord, phrase_id: str) -> None:
    awaiting = json.loads(view.awaiting_json)
    connection.execute(
        "UPDATE current_view SET awaiting_json=? WHERE language=?",
        (json.dumps([*awaiting, phrase_id]), view.language),
    )


def _continue(
    connection: sqlite3.Connection,
    view: ViewRecord,
    phrase: ShownPhraseRecord,
    rehearsal: bool,
    rng: random.Random,
) -> bool:
    """Finishes an ungraded step and tells whether the next one is already on screen."""
    if view.kind is None or view.stage is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    if not rehearsal:
        finish_step(connection, phrase, view.stage)
    if view.stage == "reconstruct" and not view.practice:
        _await_recall(connection, view, phrase.id)
        return False
    # The easier puzzle belongs to the example just shown; Practice has one phrase.
    following = Appearance(
        view.kind,
        FOLLOWING[view.stage],
        bool(view.practice),
        rehearsal,
        after=view,
    )
    show_phrase(connection, phrase, following, rng)
    return True


def _outcome_kind(view: ViewRecord, outcome: Outcome) -> str:
    """How the operation is kept, once the card allows this outcome."""
    graded = view.stage == "recall"
    if outcome == "skipped":
        return "revealed_pass" if graded and view.revealed and not view.practice else "pass"
    if outcome == "continued" and graded:
        raise PracticeConflictError("Rate this card to finish it")
    if outcome != "continued" and not graded:
        raise PracticeConflictError("This step has no grade")
    if not view.revealed:
        raise PracticeConflictError("Show the phrase before rating your answer")
    return "step" if outcome == "continued" else "completion"


def _entry_counts(
    connection: sqlite3.Connection,
    now: datetime,
    zone: ZoneInfo,
    language: LearningLanguage,
    lesson_id: str | None,
) -> EntryCounts:
    return EntryCounts(
        language=language,
        lesson_id=lesson_id,
        today=practice_today(connection, now, zone, language, lesson_id),
        facts=practice_facts(connection, now, zone, language),
    )


class PracticeCompletion:
    def __init__(
        self,
        database: Database,
        clock: Callable[[], datetime] | None = None,
        rng: random.Random | None = None,
    ):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))
        self.rng = rng or random.Random()  # noqa: S311

    def complete(self, request: CompletionRequest) -> CompletionResult:
        payload = request.model_dump_json()
        with self.database.write() as connection:
            # A persisted completion answers its exact retry before the view is checked.
            previous = connection.execute(
                "SELECT kind, request_json, result_json FROM operations WHERE id=?",
                (request.completion_id,),
            ).fetchone()
            if previous:
                if (
                    previous["kind"] not in {"completion", "pass", "revealed_pass", "step"}
                    or previous["request_json"] != payload
                ):
                    raise PracticeConflictError("This completion ID was used for another action")
                receipt = CompletionReceipt.model_validate_json(previous["result_json"])
                return CompletionResult(receipt=receipt, replayed=True, state=None, counts=None)
            now = self.clock()
            zone = learning_zone(connection)
            day = learning_day(zone, now)
            view = require_view(connection, day, request)
            phrase = view_phrase(connection, view)
            if view.kind is None or view.stage is None or view.sentence_id is None:
                raise StaleViewError("This card is no longer current. Open Daily to continue.")
            kind = _outcome_kind(view, request.outcome)
            rating: Rating | None = None
            fsrs_updated = shown = False
            if request.outcome == "skipped":
                _pass_card(connection, view, phrase.id)
            elif request.outcome == "continued":
                rehearsal = bool(view.practice) and is_rehearsal(zone, phrase, now)
                shown = _continue(connection, view, phrase, rehearsal, self.rng)
            else:
                rating = request.outcome
                fsrs_updated = apply_rating(connection, phrase, rating, now, zone)
                if fsrs_updated:
                    remember_recall(connection, view)
            receipt = CompletionReceipt(
                completion_id=request.completion_id,
                phrase_id=phrase.id,
                sentence_id=view.sentence_id,
                learning_date=day,
                mode=view_mode(view),
                kind=view.kind,
                stage=view.stage,
                rating=rating,
                skipped=request.outcome == "skipped",
                fsrs_updated=fsrs_updated,
            )
            if rating is not None:
                log_grade(connection, receipt, phrase, now)
            connection.execute(
                "INSERT INTO operations (id, kind, request_json, result_json) VALUES (?, ?, ?, ?)",
                (request.completion_id, kind, payload, receipt.model_dump_json()),
            )
            if view.practice and not shown:
                # Practice returns to details; the next Daily selects a fresh regular view.
                clear_phrase(connection, view.language)
                state = PracticeState(
                    card=None,
                    progress=daily_progress(connection, day, view.language),
                    message=None,
                )
            else:
                if not shown:
                    advance(connection, now, zone, view.language, self.rng)
                state = practice_state(connection, now, zone, view.language)
            return CompletionResult(
                receipt=receipt,
                replayed=False,
                state=state,
                counts=_entry_counts(connection, now, zone, view.language, view.lesson_id),
            )

    def grade_skipped(self, request: GradeSkippedRequest) -> GradeSkippedResult:
        with self.database.write() as connection:
            row = connection.execute(
                "SELECT practice_log.rating, practice_log.fsrs_updated, practice_log.language, "
                "operations.result_json "
                "FROM operations LEFT JOIN practice_log ON practice_log.id=operations.id "
                "WHERE operations.id=? AND operations.kind='revealed_pass'",
                (request.completion_id,),
            ).fetchone()
            if row is None:
                raise PracticeConflictError("This skipped card cannot be graded.")
            receipt = CompletionReceipt.model_validate_json(row["result_json"])
            now = self.clock()
            zone = learning_zone(connection)
            day = learning_day(zone, now)
            if row["rating"] and row["rating"] != request.rating:
                raise PracticeConflictError("This card already has a saved grade.")
            updated = bool(row["fsrs_updated"])
            language = row["language"]
            phrase = None
            if not row["rating"]:
                phrase = fetch_one(
                    connection,
                    ShownPhraseRecord,
                    "SELECT phrases.*, lessons.title AS lesson_title FROM phrases "
                    "JOIN lessons ON lessons.id=phrases.lesson_id WHERE phrases.id=?",
                    (receipt.phrase_id,),
                )
                if phrase is None or receipt.learning_date != day:
                    raise PracticeConflictError(
                        "This skipped card is no longer available to grade.",
                    )
                updated = apply_rating(connection, phrase, request.rating, now, zone)
                language = phrase.language
            grade = receipt.model_copy(
                update={"rating": request.rating, "skipped": False, "fsrs_updated": updated},
            )
            if phrase is not None:
                log_grade(connection, grade, phrase, now)
            view = load_view(connection, language)
            lesson_id = view.lesson_id if view else None
            return GradeSkippedResult(
                receipt=grade,
                progress=daily_progress(connection, day, language),
                counts=_entry_counts(connection, now, zone, language, lesson_id),
            )
