import json
import random
import sqlite3
from datetime import datetime

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.allowance import daily_progress
from phrase_gym.server.appearance import next_appearance, show_phrase
from phrase_gym.server.practice_views import clear_phrase, load_view
from phrase_gym.server.records import PhraseRecord, ViewRecord, fetch_all
from phrase_gym.server.scheduling import effective_due


def _lesson_filter(view: ViewRecord) -> tuple[str, tuple[str, ...]]:
    lesson = view.lesson_id
    if lesson:
        return " AND language=? AND lesson_id=?", (view.language, lesson)
    return " AND language=?", (view.language,)


def due_phrases(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
) -> list[PhraseRecord]:
    clause, parameters = _lesson_filter(view)
    skipped = set(json.loads(view.skipped_json))
    rows = fetch_all(
        connection,
        PhraseRecord,
        "SELECT * FROM phrases WHERE studied_at IS NOT NULL AND due_at<=?"  # noqa: S608
        f"{clause} ORDER BY due_at, created_at, position, id",
        (now.isoformat(), *parameters),
    )
    return [row for row in rows if row.id not in skipped and effective_due(connection, row) <= now]


def new_phrases(connection: sqlite3.Connection, view: ViewRecord) -> list[PhraseRecord]:
    clause, parameters = _lesson_filter(view)
    skipped = set(json.loads(view.skipped_json))
    rows = fetch_all(
        connection,
        PhraseRecord,
        f"SELECT * FROM phrases WHERE studied_at IS NULL{clause} "  # noqa: S608
        "ORDER BY created_at, position, id",
        parameters,
    )
    return [row for row in rows if row.id not in skipped]


def draw_phrase(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
    day: str,
    rng: random.Random,
) -> PhraseRecord | None:
    progress = daily_progress(connection, day, view.language)
    due_left = max(progress.due_allowance - progress.due_completed, 0)
    new_left = max(progress.new_allowance - progress.new_completed, 0)
    # FSRS needs the longest-due phrases reviewed first; only their order within the session varies.
    due = due_phrases(connection, view, now)[:due_left]
    fresh = new_phrases(connection, view)
    # A phrase keeps its slot from its first step to its first grade, so begun ones come first.
    begun = [phrase for phrase in fresh if phrase.next_stage != "discover"] if new_left else []
    unmet = [phrase for phrase in fresh if phrase.next_stage == "discover"]
    unmet_slots = min(max(new_left - len(begun), 0), len(unmet))
    if len(due) + len(begun) + unmet_slots > 1:
        # The view still names the phrase just practised; another one comes in between.
        due = [phrase for phrase in due if phrase.id != view.phrase_id]
        begun = [phrase for phrase in begun if phrase.id != view.phrase_id]
    # One chance per remaining slot shuffles due and new phrases uniformly through the session.
    slots = [*due, *[begun] * min(new_left, len(begun)), *[unmet] * unmet_slots]
    if not slots:
        return None
    drawn = rng.choice(slots)
    return rng.choice(drawn) if isinstance(drawn, list) else drawn


def advance(
    connection: sqlite3.Connection,
    now: datetime,
    day: str,
    language: LearningLanguage,
    rng: random.Random,
) -> None:
    view = load_view(connection, language)
    if view is None:
        return
    phrase = draw_phrase(connection, view, now, day, rng)
    if phrase is None:
        clear_phrase(connection, language)
    else:
        show_phrase(connection, phrase, next_appearance(phrase), rng)
