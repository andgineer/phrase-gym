import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.allowance import daily_progress
from phrase_gym.server.phrase_counts import SCHEDULE_COLUMNS, schedule_summary
from phrase_gym.server.practice_contracts import PracticeProgress, PracticeState
from phrase_gym.server.practice_views import load_view, practice_card, view_phrase
from phrase_gym.server.records import ScheduleRecord, ViewRecord, fetch_all
from phrase_gym.server.scheduling import learning_day


def finished_message(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
    zone: ZoneInfo,
    progress: PracticeProgress,
) -> str:
    lesson = view.lesson_id
    clause, parameters = (
        (" WHERE language=? AND lesson_id=?", (view.language, lesson))
        if lesson
        else (" WHERE language=?", (view.language,))
    )
    phrases = fetch_all(
        connection,
        ScheduleRecord,
        f"SELECT {SCHEDULE_COLUMNS} FROM phrases{clause}",  # noqa: S608
        parameters,
    )
    if not phrases:
        return (
            "No phrases in this lesson." if lesson else "Add your first phrase with Coach to begin."
        )
    summary = schedule_summary(zone, phrases, now)
    if view.origin == "extra":
        waiting = (summary.due_count and progress.due_allowance) or (
            summary.new_count and progress.new_allowance
        )
        finished = "Today's Extra practice is complete." if waiting else "Nothing waiting today."
    else:
        completed = progress.due_completed + progress.new_completed
        finished = "Today's practice is complete." if completed else "Nothing waiting today."
    if summary.due_count or summary.new_count or not summary.next_due:
        return finished
    return f"{finished} Next due: {summary.next_due}."


def practice_state(
    connection: sqlite3.Connection,
    now: datetime,
    zone: ZoneInfo,
    language: LearningLanguage,
) -> PracticeState:
    day = learning_day(zone, now)
    view = load_view(connection, language)
    progress = daily_progress(connection, day, language)
    if view is None or view.learning_date != day:
        return PracticeState(card=None, progress=progress, message=None)
    if view.phrase_id:
        card = practice_card(connection, view, view_phrase(connection, view), now, zone)
        return PracticeState(card=card, progress=progress, message=None)
    return PracticeState(
        card=None,
        progress=progress,
        message=finished_message(connection, view, now, zone, progress),
    )
