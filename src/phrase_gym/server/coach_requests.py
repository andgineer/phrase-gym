import hashlib
import json
import sqlite3
from typing import Literal

from phrase_gym.contracts.coach_contracts import CoachClaim, CoachWork
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.coach_api_contracts import CoachRequest, CoachSubmission
from phrase_gym.server.import_notices import clear_notice, record_notice
from phrase_gym.server.importer import import_row, now, public_status, result_hash
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID, eligible, resolve_destination
from phrase_gym.server.records import ImportRecord, fetch_one
from phrase_gym.server.reference_audio import ImportConflictError
from phrase_gym.server.settings_store import read_settings
from phrase_gym.server.storage import Database

PENDING = ("pending", "preparing")


def normalized(text: str) -> str:
    return " ".join(text.split()).casefold()


def request_id(text: str, learning_language: LearningLanguage) -> str:
    # English requests keep the identity they had before the language was recorded.
    key = normalized(text)
    if learning_language != "en":
        # German capitalisation tells words apart, as in Morgen (morning) and morgen (tomorrow).
        key = f"{learning_language}\n{' '.join(text.split())}"
    return "coach-" + hashlib.sha256(key.encode()).hexdigest()[:32]


def request_language(row: ImportRecord) -> LearningLanguage:
    return json.loads(row.payload).get("learning_language", "en")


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


def coach_row(connection: sqlite3.Connection, package_id: str) -> ImportRecord:
    row = import_row(connection, package_id)
    if row is None or row.kind != "coach":
        raise KeyError(package_id)
    return row


def requeue(connection: sqlite3.Connection, package_id: str, lesson_id: str) -> None:
    connection.execute(
        "UPDATE imports SET status='pending', error=NULL, added_count=NULL, result_id=NULL, "
        "result_hash=NULL, retry_helps=1, dismissed=0, correction_json=NULL, destination_id=? "
        "WHERE package_id=?",
        (lesson_id, package_id),
    )
    clear_notice(connection, package_id)


def _in_library(connection: sqlite3.Connection, package_id: str) -> bool:
    return bool(
        connection.execute(
            "SELECT 1 FROM phrases WHERE source_id=? AND item_id=?",
            (COACH_SOURCE_ID, package_id),
        ).fetchone(),
    )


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
        "UPDATE imports SET status='error', error=?, retry_helps=?, dismissed=0 WHERE package_id=?",
        (message, int(retry_helps), package_id),
    )
    # Practice announces retryable failures; a language decision stays in Coach.
    if retry_helps:
        record_notice(connection, package_id, now())


def _outcome(
    connection: sqlite3.Connection,
    row: ImportRecord,
) -> Literal["saved", "waiting", "in_library", "rejected"]:
    if row.status in PENDING:
        return "waiting"
    if row.status == "added" and _in_library(connection, row.package_id):
        return "in_library"
    if row.status == "error" and not row.retry_helps:
        # Unchanged text gets the same language decision, so the inbox shows it again.
        connection.execute("UPDATE imports SET dismissed=0 WHERE package_id=?", (row.package_id,))
        return "rejected"
    return "saved"


class CoachRequests:
    """Typed Coach-field text waiting for, failing or finishing preparation."""

    def __init__(self, database: Database):
        self.database = database

    def submit(self, request: CoachRequest) -> CoachSubmission:
        text, language = request.text, request.learning_language
        package_id = request_id(text, language)
        with self.database.write() as connection:
            row = import_row(connection, package_id)
            if row is not None and row.kind != "coach":
                raise ImportConflictError(f"{package_id} already names an external package.")
            outcome = _outcome(connection, row) if row else "saved"
            lesson_id = row.destination_id if row else None
            if outcome == "saved":
                created_at = now()
                lesson_id = resolve_destination(
                    connection,
                    request.destination,
                    language,
                    created_at,
                )
                if row is None:
                    self._enqueue(connection, package_id, request, lesson_id, created_at)
                else:
                    requeue(connection, package_id, lesson_id)
            return CoachSubmission(request_id=package_id, outcome=outcome, lesson_id=lesson_id)

    @staticmethod
    def _enqueue(
        connection: sqlite3.Connection,
        package_id: str,
        request: CoachRequest,
        lesson_id: str,
        created_at: str,
    ) -> None:
        text, language = request.text, request.learning_language
        settings = read_settings(connection)
        payload = {
            "text": text,
            "learning_language": language,
            "native_language": settings.native_language,
            "translation": settings.translates(language),
        }
        connection.execute(
            "INSERT INTO imports (package_id, content_hash, payload, status, created_at, "
            "kind, destination_id) VALUES (?, ?, ?, 'pending', ?, 'coach', ?)",
            (package_id, result_hash(normalized(text)), json.dumps(payload), created_at, lesson_id),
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
            row = coach_row(connection, package_id)
            if row.status in PENDING:
                if destination_exists(connection, row):
                    record_failure(connection, package_id, message, retry_helps)
                else:
                    record_failure(connection, package_id, missing_destination(row))
            return public_status(coach_row(connection, package_id))
