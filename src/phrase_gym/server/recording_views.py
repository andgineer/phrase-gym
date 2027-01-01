import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from phrase_gym.server.contracts import Prompt, SavedRecording
from phrase_gym.server.records import RecordingRecord, fetch_all
from phrase_gym.server.scheduling import learning_day


def saved_recording(zone: ZoneInfo, row: RecordingRecord) -> SavedRecording:
    captured = datetime.fromisoformat(row.captured_at)
    return SavedRecording(
        id=row.id,
        captured_at=captured.astimezone(UTC).isoformat(timespec="milliseconds"),
        learning_date=learning_day(zone, captured),
        mime_type=row.mime_type,
        duration_ms=row.duration_ms,
        complete=bool(row.complete),
        byte_length=row.byte_length,
        url=f"/api/recordings/{row.id}/audio",
        mode=row.mode,
        kind=row.kind,
        stage=row.stage,
        prompt=Prompt.model_validate_json(row.prompt_json),
        hint=row.hint,
        answer=row.answer_snapshot,
    )


def view_recordings(
    connection: sqlite3.Connection,
    zone: ZoneInfo,
    view_token: str,
) -> list[SavedRecording]:
    rows = fetch_all(
        connection,
        RecordingRecord,
        "SELECT * FROM recordings WHERE view_token=? ORDER BY captured_at, id",
        (view_token,),
    )
    return [saved_recording(zone, row) for row in rows]
