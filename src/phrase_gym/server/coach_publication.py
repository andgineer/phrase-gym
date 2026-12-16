import sqlite3

from phrase_gym.contracts.coach_contracts import CoachResult
from phrase_gym.server.coach_cards import coach_card
from phrase_gym.server.coach_notices import coach_notice, record_coach_notice
from phrase_gym.server.coach_receipts import finished_receipts, published_card
from phrase_gym.server.coach_requests import (
    PENDING,
    coach_row,
    destination_exists,
    find_request,
    missing_destination,
    receipt,
    record_failure,
    request_language,
    request_text,
    request_work,
    retire,
)
from phrase_gym.server.importer import now, public_status, result_hash
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID
from phrase_gym.server.library_match import library_match
from phrase_gym.server.publication import (
    ReadyBatch,
    publication_files,
    publish_batch,
    reject_item_conflicts,
)
from phrase_gym.server.records import CoachNoticeRecord
from phrase_gym.server.reference_audio import ImportConflictError
from phrase_gym.server.storage import Database


def _identity(result: CoachResult) -> str:
    """The result ID with a digest of the card, its audio and any correction."""
    kind, card = ("phrase", result.phrase) if result.phrase else ("basic", result.basic)
    hashed = {
        kind: card.model_dump(mode="json") if card else None,
        "reference": result.reference,
    }
    if result.correction:
        # Added only when present so the digest matches the one older requests recorded.
        hashed["correction"] = result.correction.model_dump(mode="json")
        hashed["target"] = result.target
    return f"{result.result_id}:{result_hash(hashed)}"


def _added(package_id: str, count: int) -> dict[str, object]:
    return {"package_id": package_id, "status": "added", "error": None, "added_count": count}


def _acknowledged(
    connection: sqlite3.Connection,
    package_id: str,
    identity: str,
) -> dict[str, object]:
    """Answers the same result delivered again after its request finished; others change nothing."""
    finished = finished_receipts(connection, package_id)
    if not finished:
        raise KeyError(package_id)
    if not any(item.result == identity for item in finished):
        raise ImportConflictError("A different result was already published for this request.")
    notice = coach_notice(connection, package_id)
    return _added(package_id, 0 if notice and notice.outcome == "in_library" else 1)


class CoachPublication:
    def __init__(self, database: Database):
        self.database = database

    def publish(self, package_id: str, result: CoachResult) -> dict[str, object]:
        identity = _identity(result)
        with self.database.read() as connection:
            row = find_request(connection, package_id)
        # Audio is decoded before taking the write lock.
        prepared = coach_card(request_work(row), result) if row else None
        correction = result.corrected()
        with publication_files() as created, self.database.write() as connection:
            row = find_request(connection, package_id)
            if row is None or prepared is None:
                return _acknowledged(connection, package_id, identity)
            if row.status not in PENDING:
                raise ImportConflictError("This request is not waiting for preparation.")
            if not destination_exists(connection, row):
                record_failure(connection, package_id, missing_destination(row))
                return public_status(coach_row(connection, package_id))
            language = request_language(row)
            finished = receipt(row, identity)
            # Comparing under the write lock lets only one of two identical cards publish.
            match = library_match(connection, language, prepared.content)
            if match is None:
                reject_item_conflicts(connection, COACH_SOURCE_ID, [prepared])
                batch = ReadyBatch(
                    package_id,
                    COACH_SOURCE_ID,
                    language,
                    [(str(row.destination_id), prepared)],
                )
                publish_batch(
                    connection,
                    self.database.data_dir,
                    batch,
                    (result.result_id, identity),
                    created,
                )
                connection.execute(
                    "UPDATE phrases SET coach_receipt=? WHERE source_id=? AND item_id=?",
                    (finished.dump(), COACH_SOURCE_ID, package_id),
                )
            card = published_card(connection, package_id)
            if match is not None or correction is not None:
                record_coach_notice(
                    connection,
                    CoachNoticeRecord(
                        request_id=package_id,
                        outcome="corrected" if match is None else "in_library",
                        text=request_text(row),
                        learning_language=language,
                        reason=None,
                        correction_json=correction.model_dump_json() if correction else None,
                        phrase_id=match or (card["id"] if card else None),
                        receipt=finished.dump(),
                        created_at=now(),
                    ),
                )
            retire(connection, package_id)
            return _added(package_id, 0 if match else 1)
