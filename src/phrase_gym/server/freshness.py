import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.scheduling import next_day_start


def fresh_until(
    connection: sqlite3.Connection,
    now: datetime,
    zone: ZoneInfo,
    language: LearningLanguage,
) -> str:
    """When the language's counts can change by time alone: a new learning day or a phrase due."""
    # A raw due date never follows its effective one, so it can only end a reading early.
    row = connection.execute(
        "SELECT MIN(due_at) FROM phrases WHERE studied_at IS NOT NULL AND due_at>? AND language=?",
        (now.isoformat(), language),
    ).fetchone()
    until = next_day_start(zone, now)
    if row[0] is not None:
        until = min(until, datetime.fromisoformat(row[0]))
    return until.isoformat()


def coach_pending(connection: sqlite3.Connection) -> int:
    return connection.execute(
        "SELECT COUNT(*) FROM imports WHERE kind='coach' AND status IN ('pending', 'preparing')",
    ).fetchone()[0]
