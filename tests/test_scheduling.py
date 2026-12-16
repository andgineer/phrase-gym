import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from phrase_gym.server import scheduling
from phrase_gym.server.records import ScheduleRecord


def test_an_already_due_card_reopens_at_local_midnight_after_a_grade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(scheduling, "learning_zone", lambda connection: ZoneInfo("Europe/Belgrade"))
    reviewed_at = datetime(2026, 3, 28, 23, tzinfo=UTC)
    midnight = datetime(2026, 3, 29, 22, tzinfo=UTC)
    phrase = ScheduleRecord(
        studied_at="2026-03-27T12:00:00+00:00",
        due_at=reviewed_at.isoformat(),
        last_review=reviewed_at.isoformat(),
    )

    with closing(sqlite3.connect(":memory:")) as connection:
        before_midnight = midnight - timedelta(seconds=1)
        assert scheduling.learning_day(connection, before_midnight) == "2026-03-29"
        assert scheduling.learning_day(connection, midnight) == "2026-03-30"
        assert scheduling.graded_today(connection, phrase, "2026-03-29")
        assert not scheduling.graded_today(connection, phrase, "2026-03-30")
        assert before_midnight < scheduling.effective_due(connection, phrase) == midnight
