import dataclasses
import sqlite3

from phrase_gym.server.records import CoachNoticeRecord, fetch_all, fetch_one


def record_coach_notice(connection: sqlite3.Connection, notice: CoachNoticeRecord) -> None:
    values = dataclasses.asdict(notice)
    columns = ",".join(values)
    placeholders = ",".join(f":{name}" for name in values)
    connection.execute(
        f"INSERT INTO coach_notices ({columns}) VALUES ({placeholders})",  # noqa: S608
        values,
    )


def coach_notice(connection: sqlite3.Connection, request_id: str) -> CoachNoticeRecord | None:
    return fetch_one(
        connection,
        CoachNoticeRecord,
        "SELECT * FROM coach_notices WHERE request_id=?",
        (request_id,),
    )


def coach_notices(connection: sqlite3.Connection) -> list[CoachNoticeRecord]:
    return fetch_all(connection, CoachNoticeRecord, "SELECT * FROM coach_notices")


def remove_coach_notice(connection: sqlite3.Connection, request_id: str) -> bool:
    deleted = connection.execute("DELETE FROM coach_notices WHERE request_id=?", (request_id,))
    return deleted.rowcount > 0
