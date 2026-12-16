import json
import sqlite3

from phrase_gym.contracts.coach_contracts import CoachClaim, CoachWork
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.coach_api_contracts import CoachRequest, CoachSubmission
from phrase_gym.server.coach_notices import coach_notice, record_coach_notice
from phrase_gym.server.import_notices import clear_notice, record_notice
from phrase_gym.server.importer import import_row, now, public_status, result_hash
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID, eligible, resolve_destination
from phrase_gym.server.records import CoachNoticeRecord, ImportRecord, fetch_one
from phrase_gym.server.reference_audio import ImportConflictError
from phrase_gym.server.settings_store import read_settings
from phrase_gym.server.storage import Database

PENDING = ("pending", "preparing")


def request_language(row: ImportRecord) -> LearningLanguage:
    return json.loads(row.payload).get("learning_language", "en")


def request_text(row: ImportRecord) -> str:
    return json.loads(row.payload)["text"]


def request_work(row: ImportRecord) -> CoachWork:
    """The languages captured at submission; older requests read as English, translation off."""
    payload = json.loads(row.payload)
    return CoachWork(
        package_id=row.package_id,
        text=payload["text"],
        learning_language=request_language(row),
        native_language=payload.get("native_language", "en"),
        translation=payload.get("translation", False),
    )


def find_request(connection: sqlite3.Connection, package_id: str) -> ImportRecord | None:
    row = import_row(connection, package_id)
    return row if row is not None and row.kind == "coach" else None


def coach_row(connection: sqlite3.Connection, package_id: str) -> ImportRecord:
    row = find_request(connection, package_id)
    if row is None:
        raise KeyError(package_id)
    return row


def published_card(connection: sqlite3.Connection, request_id: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM phrases WHERE source_id=? AND item_id=?",
        (COACH_SOURCE_ID, request_id),
    ).fetchone()


def requeue(connection: sqlite3.Connection, package_id: str, lesson_id: str) -> None:
    connection.execute(
        "UPDATE imports SET status='pending', error=NULL, retry_helps=1, destination_id=? "
        "WHERE package_id=?",
        (lesson_id, package_id),
    )
    clear_notice(connection, package_id)


def retire(connection: sqlite3.Connection, package_id: str) -> None:
    clear_notice(connection, package_id)
    connection.execute("DELETE FROM imports WHERE package_id=?", (package_id,))


def destination_exists(connection: sqlite3.Connection, row: ImportRecord) -> bool:
    return eligible(connection, row.destination_id, request_language(row))


def missing_destination(row: ImportRecord) -> str:
    if json.loads(row.payload).get("native_language") == "ru":
        return "Выбранный урок удалён. Выберите другой урок, чтобы повторить попытку."
    return "The destination lesson was deleted. Choose another lesson to try again."


def record_failure(
    connection: sqlite3.Connection,
    package_id: str,
    message: str,
    retry_helps: bool = True,
) -> None:
    connection.execute(
        "UPDATE imports SET status='error', error=?, retry_helps=? WHERE package_id=?",
        (message, int(retry_helps), package_id),
    )
    # Practice announces retryable failures; a language decision stays in Coach.
    if retry_helps:
        record_notice(connection, package_id, now())


def _rejected(package_id: str, reason: str) -> dict[str, object]:
    return {"package_id": package_id, "status": "error", "error": reason, "added_count": None}


def _reject(connection: sqlite3.Connection, row: ImportRecord, reason: str) -> None:
    record_coach_notice(
        connection,
        CoachNoticeRecord(
            request_id=row.package_id,
            outcome="rejected",
            text=request_text(row),
            learning_language=request_language(row),
            reason=reason,
            correction_json=None,
            phrase_id=None,
            result_identity=None,
            created_at=now(),
        ),
    )
    retire(connection, row.package_id)


def _finished_failure(
    connection: sqlite3.Connection,
    package_id: str,
    reason: str,
) -> dict[str, object]:
    notice = coach_notice(connection, package_id)
    if notice is None and published_card(connection, package_id) is None:
        raise KeyError(package_id)
    if notice is not None and notice.outcome == "rejected" and notice.reason == reason:
        return _rejected(package_id, reason)
    raise ImportConflictError("This request has already finished.")


class CoachRequests:
    """Typed Coach-field text while it waits for, undergoes or fails preparation."""

    def __init__(self, database: Database):
        self.database = database

    def submit(self, request: CoachRequest) -> CoachSubmission:
        package_id = request.request_id
        digest = result_hash(request.model_dump(mode="json"))
        with self.database.write() as connection:
            row = import_row(connection, package_id)
            if row is not None:
                if row.kind != "coach" or row.content_hash != digest:
                    raise ImportConflictError(
                        f"{package_id} already names other material; send it with a new ID.",
                    )
                return CoachSubmission(request_id=package_id, lesson_id=row.destination_id)
            card = published_card(connection, package_id)
            if card is not None or coach_notice(connection, package_id) is not None:
                # The send already finished; its lost response must not prepare it twice.
                return CoachSubmission(
                    request_id=package_id,
                    lesson_id=card["lesson_id"] if card else None,
                )
            created_at = now()
            lesson_id = resolve_destination(
                connection,
                request.destination,
                request.learning_language,
                created_at,
            )
            self._enqueue(connection, request, digest, lesson_id, created_at)
            replaced = find_request(connection, request.replaces) if request.replaces else None
            if replaced is not None and replaced.status == "error":
                retire(connection, replaced.package_id)
            return CoachSubmission(request_id=package_id, lesson_id=lesson_id)

    @staticmethod
    def _enqueue(
        connection: sqlite3.Connection,
        request: CoachRequest,
        digest: str,
        lesson_id: str,
        created_at: str,
    ) -> None:
        language = request.learning_language
        settings = read_settings(connection)
        payload = {
            "text": request.text,
            "learning_language": language,
            "native_language": settings.native_language,
            "translation": settings.translates(language),
        }
        connection.execute(
            "INSERT INTO imports (package_id, content_hash, payload, status, created_at, "
            "kind, destination_id) VALUES (?, ?, ?, 'pending', ?, 'coach', ?)",
            (request.request_id, digest, json.dumps(payload), created_at, lesson_id),
        )

    def next_work(self) -> CoachClaim | None:
        with self.database.write() as connection:
            while row := fetch_one(
                connection,
                ImportRecord,
                "SELECT * FROM imports WHERE kind='coach' AND status IN ('pending', 'preparing') "
                "ORDER BY created_at LIMIT 1",
            ):
                if not destination_exists(connection, row):
                    record_failure(connection, row.package_id, missing_destination(row))
                    continue
                connection.execute(
                    "UPDATE imports SET status='preparing' WHERE package_id=?",
                    (row.package_id,),
                )
                settings = read_settings(connection)
                return CoachClaim(
                    **request_work(row).model_dump(),
                    provider=settings.coach_provider,
                    speech_backend=settings.coach_speech_backend,
                )
        return None

    def fail(self, package_id: str, message: str, retry_helps: bool = True) -> dict[str, object]:
        with self.database.write() as connection:
            row = find_request(connection, package_id)
            if row is None:
                return _finished_failure(connection, package_id, message)
            if row.status not in PENDING:
                return public_status(row)
            if not destination_exists(connection, row):
                record_failure(connection, package_id, missing_destination(row))
            elif retry_helps:
                record_failure(connection, package_id, message)
            else:
                _reject(connection, row, message)
                return _rejected(package_id, message)
            return public_status(coach_row(connection, package_id))
