from phrase_gym.contracts.coach_contracts import CoachResult
from phrase_gym.server.coach_cards import coach_card
from phrase_gym.server.coach_requests import (
    PENDING,
    coach_row,
    destination_exists,
    missing_destination,
    record_failure,
    request_work,
)
from phrase_gym.server.importer import public_status, result_hash
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID
from phrase_gym.server.publication import (
    ReadyBatch,
    publication_files,
    publish_batch,
    reject_item_conflicts,
)
from phrase_gym.server.reference_audio import ImportConflictError
from phrase_gym.server.storage import Database


class CoachPublication:
    def __init__(self, database: Database):
        self.database = database

    def publish(self, package_id: str, result: CoachResult) -> dict[str, object]:
        kind, card = ("phrase", result.phrase) if result.phrase else ("basic", result.basic)
        hashed = {
            kind: card.model_dump(mode="json") if card else None,
            "reference": result.reference,
        }
        if result.correction:
            # Only added when present, so results published before corrections keep their hash.
            hashed["correction"] = result.correction.model_dump(mode="json")
            hashed["target"] = result.target
        digest = result_hash(hashed)
        with self.database.read() as connection:
            work = request_work(coach_row(connection, package_id))
        # Audio is decoded before taking the write lock.
        prepared = coach_card(work, result)
        correction = result.corrected()
        with publication_files() as created, self.database.write() as connection:
            row = coach_row(connection, package_id)
            if row.status == "added":
                if row.result_id != result.result_id or row.result_hash != digest:
                    raise ImportConflictError(
                        "A different result was already published for this request.",
                    )
                return public_status(row)
            if row.status not in PENDING:
                raise ImportConflictError("This request is not waiting for preparation.")
            if row.destination_id is None or not destination_exists(connection, row):
                record_failure(connection, package_id, missing_destination(row))
            else:
                reject_item_conflicts(connection, COACH_SOURCE_ID, [prepared])
                batch = ReadyBatch(
                    package_id,
                    COACH_SOURCE_ID,
                    work.learning_language,
                    [(row.destination_id, prepared)],
                )
                publish_batch(
                    connection,
                    self.database.data_dir,
                    batch,
                    (result.result_id, digest),
                    created,
                )
                connection.execute(
                    "UPDATE imports SET correction_json=?, dismissed=0 WHERE package_id=?",
                    (correction.model_dump_json() if correction else None, package_id),
                )
            return public_status(coach_row(connection, package_id))
