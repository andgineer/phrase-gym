import json
import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.allowance import daily_progress
from phrase_gym.server.appearance import next_appearance, show_phrase
from phrase_gym.server.practice_views import clear_phrase, load_view
from phrase_gym.server.records import PhraseRecord, ViewRecord, fetch_all, fetch_one
from phrase_gym.server.scheduling import effective_due, graded_today, learning_day


def _lesson_filter(view: ViewRecord) -> tuple[str, tuple[str, ...]]:
    lesson = view.lesson_id
    if lesson:
        return " AND language=? AND lesson_id=?", (view.language, lesson)
    return " AND language=?", (view.language,)


def due_phrases(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
    zone: ZoneInfo,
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
    return [row for row in rows if row.id not in skipped and effective_due(zone, row) <= now]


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


@dataclass(frozen=True, slots=True)
class Waiting:
    """The phrases of one category that a session still delivers."""

    # Begun in this session, so neither the lesson filter nor a lowered limit drops them.
    held: list[PhraseRecord]
    others: list[PhraseRecord]
    # What today's allowance leaves for the others.
    room: int

    @property
    def count(self) -> int:
        return len(self.held) + min(len(self.others), self.room)


def _held_phrases(
    connection: sqlite3.Connection,
    view: ViewRecord,
    day: str,
    zone: ZoneInfo,
    current: str | None,
) -> list[PhraseRecord]:
    begun = dict.fromkeys([*json.loads(view.awaiting_json), *([current] if current else [])])
    skipped = set(json.loads(view.skipped_json))
    rows = [
        fetch_one(connection, PhraseRecord, "SELECT * FROM phrases WHERE id=?", (phrase_id,))
        for phrase_id in begun
        if phrase_id not in skipped
    ]
    return [row for row in rows if row and not graded_today(zone, row, day)]


def waiting_phrases(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
    zone: ZoneInfo,
    current: str | None = None,
) -> tuple[Waiting, Waiting]:
    """Due and new phrases of the session, with an unfinished current card among them."""
    day = learning_day(zone, now)
    progress = daily_progress(connection, day, view.language)
    held = _held_phrases(connection, view, day, zone, current)

    def category(
        kept: list[PhraseRecord],
        eligible: list[PhraseRecord],
        allowance: int,
        completed: int,
    ) -> Waiting:
        ids = {phrase.id for phrase in kept}
        others = [phrase for phrase in eligible if phrase.id not in ids]
        return Waiting(kept, others, max(allowance - completed - len(kept), 0))

    return (
        category(
            [phrase for phrase in held if phrase.studied_at],
            due_phrases(connection, view, now, zone),
            progress.due_allowance,
            progress.due_completed,
        ),
        category(
            [phrase for phrase in held if not phrase.studied_at],
            new_phrases(connection, view),
            progress.new_allowance,
            progress.new_completed,
        ),
    )


def draw_phrase(
    connection: sqlite3.Connection,
    view: ViewRecord,
    now: datetime,
    zone: ZoneInfo,
    rng: random.Random,
) -> PhraseRecord | None:
    due, new = waiting_phrases(connection, view, now, zone)
    # A phrase begun on an earlier day takes a new slot before an unmet one.
    begun = [phrase for phrase in new.others if phrase.next_stage != "discover"]
    unmet = [phrase for phrase in new.others if phrase.next_stage == "discover"]
    begun_slots = min(new.room, len(begun))
    unmet_slots = min(new.room - begun_slots, len(unmet))
    # One chance per remaining slot shuffles due and new phrases uniformly through the session.
    # FSRS needs the longest-due phrases reviewed first; only their order within it varies.
    slots = [
        *([phrase] for phrase in [*due.held, *due.others[: due.room], *new.held]),
        *[begun] * begun_slots,
        *[unmet] * unmet_slots,
    ]
    # The view still names the phrase just practised; another one comes in between.
    slots = [slot for slot in slots if [item.id for item in slot] != [view.phrase_id]] or slots
    return rng.choice(rng.choice(slots)) if slots else None


def advance(
    connection: sqlite3.Connection,
    now: datetime,
    zone: ZoneInfo,
    language: LearningLanguage,
    rng: random.Random,
) -> None:
    view = load_view(connection, language)
    if view is None:
        return
    phrase = draw_phrase(connection, view, now, zone, rng)
    if phrase is None:
        clear_phrase(connection, language)
    else:
        show_phrase(connection, phrase, next_appearance(phrase), rng)


def keep_begun_phrases(
    connection: sqlite3.Connection,
    now: datetime,
    zone: ZoneInfo,
    language: LearningLanguage,
    rng: random.Random,
) -> None:
    """Goes on after the open card is gone, or a new Start would drop phrases awaiting recall."""
    view = load_view(connection, language)
    if view and _held_phrases(connection, view, learning_day(zone, now), zone, None):
        advance(connection, now, zone, language, rng)
