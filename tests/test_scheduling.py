import sqlite3
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server import scheduling
from phrase_gym.server.records import ScheduleRecord
from tests.phrase_packages import lesson, make_package, phrase, publish
from tests.practice_client import Practice


def test_an_already_due_card_reopens_at_local_midnight_after_a_grade() -> None:
    zone = ZoneInfo("Europe/Belgrade")
    reviewed_at = datetime(2026, 3, 28, 23, tzinfo=UTC)
    midnight = datetime(2026, 3, 29, 22, tzinfo=UTC)
    phrase = ScheduleRecord(
        studied_at="2026-03-27T12:00:00+00:00",
        due_at=reviewed_at.isoformat(),
        last_review=reviewed_at.isoformat(),
    )

    before_midnight = midnight - timedelta(seconds=1)
    assert scheduling.learning_day(zone, before_midnight) == "2026-03-29"
    assert scheduling.learning_day(zone, midnight) == "2026-03-30"
    assert scheduling.graded_today(zone, phrase, "2026-03-29")
    assert not scheduling.graded_today(zone, phrase, "2026-03-30")
    assert before_midnight < scheduling.effective_due(zone, phrase) == midnight


def test_lesson_counts_read_settings_equally_often_for_any_number_of_studied_phrases(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    lessons = [lesson("one", "Meetings", [phrase(index) for index in range(20)])]
    publish(client, make_package(lessons=lessons))
    practice = Practice(client)
    phrase_ids = [row["id"] for row in practice.rows("SELECT id FROM phrases")]
    statements: list[str] = []
    connect = practice.database.connect

    def traced() -> sqlite3.Connection:
        connection = connect()
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(practice.database, "connect", traced)

    def settings_reads(studied: int) -> int:
        practice.make_due(*phrase_ids[:studied])
        statements.clear()
        counts = client.get("/api/lessons?language=en").json()["all_lessons"]
        assert counts["due_count"] == studied
        return sum("FROM settings" in statement for statement in statements)

    assert settings_reads(2) == settings_reads(20) > 0
