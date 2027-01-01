from collections.abc import Iterable
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.server.contracts import PracticeCounts
from phrase_gym.server.records import ScheduleRecord
from phrase_gym.server.scheduling import effective_due, learning_day

SCHEDULE_COLUMNS = "studied_at, due_at, last_review"


def schedule_summary(
    zone: ZoneInfo,
    rows: Iterable[ScheduleRecord],
    now: datetime,
) -> PracticeCounts:
    phrases = list(rows)
    due_times = [effective_due(zone, row) for row in phrases if row.studied_at]
    later = [when for when in due_times if when > now]
    return PracticeCounts(
        phrase_count=len(phrases),
        due_count=sum(when <= now for when in due_times),
        new_count=len(phrases) - len(due_times),
        next_due=learning_day(zone, min(later)) if later else None,
    )
