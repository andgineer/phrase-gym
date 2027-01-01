import sqlite3

from phrase_gym.contracts.coach_contracts import CoachCorrection
from phrase_gym.server.coach_api_contracts import CoachInbox, CoachOutcome, CoachSubmission
from phrase_gym.server.coach_notices import coach_notices, remove_coach_notice
from phrase_gym.server.coach_requests import (
    coach_row,
    destination_exists,
    missing_destination,
    request_language,
    request_text,
    requeue,
    retire,
)
from phrase_gym.server.freshness import coach_pending
from phrase_gym.server.records import CoachNoticeRecord, ImportRecord, fetch_all
from phrase_gym.server.storage import Database


def _failure(connection: sqlite3.Connection, row: ImportRecord) -> tuple[str, CoachOutcome]:
    needs_lesson = not destination_exists(connection, row)
    return row.created_at, CoachOutcome(
        request_id=row.package_id,
        text=request_text(row),
        learning_language=request_language(row),
        outcome="failed",
        reason=missing_destination(row) if needs_lesson else row.error,
        needs_lesson=needs_lesson,
        correction=None,
    )


def _notice(notice: CoachNoticeRecord) -> tuple[str, CoachOutcome]:
    correction = notice.correction_json
    return notice.created_at, CoachOutcome(
        request_id=notice.request_id,
        text=notice.text,
        learning_language=notice.learning_language,
        outcome=notice.outcome,
        reason=notice.reason,
        needs_lesson=False,
        correction=CoachCorrection.model_validate_json(correction) if correction else None,
    )


class CoachResults:
    """What the learner still needs to see from Coach: notices and failed requests."""

    def __init__(self, database: Database):
        self.database = database

    def inbox(self) -> CoachInbox:
        with self.database.snapshot() as connection:
            failures = fetch_all(
                connection,
                ImportRecord,
                "SELECT * FROM imports WHERE kind='coach' AND status='error'",
            )
            items = [_failure(connection, row) for row in failures]
            items += [_notice(notice) for notice in coach_notices(connection)]
            items.sort(key=lambda item: item[1].request_id)
            items.sort(key=lambda item: item[0], reverse=True)
            return CoachInbox(
                items=[outcome for _, outcome in items],
                pending=coach_pending(connection),
            )

    def dismiss(self, package_id: str) -> None:
        with self.database.write() as connection:
            if remove_coach_notice(connection, package_id):
                return
            row = coach_row(connection, package_id)
            if row.status != "error":
                raise ValueError("Only a result or a failed request can be dismissed.")
            # Dismissing a failure gives up the unfinished request.
            retire(connection, package_id)

    def retry(self, package_id: str) -> CoachSubmission:
        with self.database.write() as connection:
            row = coach_row(connection, package_id)
            if row.status != "error":
                raise ValueError("Only a request that failed for a service reason can be retried.")
            if not destination_exists(connection, row):
                raise ValueError(missing_destination(row))
            requeue(connection, package_id, str(row.destination_id))
        return CoachSubmission(request_id=package_id, lesson_id=row.destination_id)
