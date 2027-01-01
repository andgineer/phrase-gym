import json
import sqlite3
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import PracticeMode
from phrase_gym.server.practice_contracts import (
    CardAnswer,
    PracticeCard,
    RatingReturnDays,
    ViewAction,
)
from phrase_gym.server.puzzles import puzzle_prompt, stage_puzzles, text_parts
from phrase_gym.server.recording_views import view_recordings
from phrase_gym.server.records import (
    PhraseRecord,
    SentenceRecord,
    ShownPhraseRecord,
    ViewRecord,
    fetch_one,
)
from phrase_gym.server.scheduling import next_day_start, return_days
from phrase_gym.server.sentences import find_sentence, reference_url


class PracticeConflictError(ValueError):
    pass


class StaleViewError(PracticeConflictError):
    pass


def load_view(connection: sqlite3.Connection, language: LearningLanguage) -> ViewRecord | None:
    return fetch_one(
        connection,
        ViewRecord,
        "SELECT * FROM current_view WHERE language=?",
        (language,),
    )


def view_mode(view: ViewRecord) -> PracticeMode:
    return "practice" if view.practice else view.origin


def start_traversal(
    connection: sqlite3.Connection,
    day: str,
    language: LearningLanguage,
    origin: str,
    lesson_id: str | None,
) -> None:
    # Pass and step receipts only support retries and grading within their traversal; another
    # language's traversal keeps its own.
    connection.execute(
        "DELETE FROM operations WHERE kind IN ('pass', 'revealed_pass', 'step') AND "
        "json_extract(result_json, '$.phrase_id') NOT IN "
        "(SELECT id FROM phrases WHERE language<>?)",
        (language,),
    )
    connection.execute(
        "INSERT OR REPLACE INTO current_view (language, traversal_id, learning_date, origin, "
        "lesson_id, skipped_json, practice, revealed) VALUES (?,?,?,?,?,'[]',0,0)",
        (language, str(uuid4()), day, origin, lesson_id),
    )


def clear_phrase(connection: sqlite3.Connection, language: LearningLanguage) -> None:
    connection.execute(
        "UPDATE current_view SET phrase_id=NULL, sentence_id=NULL, view_token=NULL, kind=NULL, "
        "stage=NULL, practice=0, revealed=0, puzzle_index=NULL, hint_index=NULL, "
        "easier_index=NULL, easier_hint_index=NULL WHERE language=?",
        (language,),
    )


def require_view(connection: sqlite3.Connection, day: str, action: ViewAction) -> ViewRecord:
    # A view token names its language's view, so card actions need no language of their own.
    view = fetch_one(
        connection,
        ViewRecord,
        "SELECT * FROM current_view WHERE view_token=?",
        (action.view_token,),
    )
    if (
        view is None
        or view.learning_date != day
        or view.view_token != action.view_token
        or view.phrase_id != action.phrase_id
    ):
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    return view


def view_phrase(connection: sqlite3.Connection, view: ViewRecord) -> ShownPhraseRecord:
    phrase = fetch_one(
        connection,
        ShownPhraseRecord,
        "SELECT phrases.*, lessons.title AS lesson_title FROM phrases "
        "JOIN lessons ON lessons.id=phrases.lesson_id WHERE phrases.id=?",
        (view.phrase_id,),
    )
    if phrase is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    return phrase


def view_sentence(connection: sqlite3.Connection, view: ViewRecord) -> SentenceRecord:
    sentence = find_sentence(connection, view.sentence_id)
    if sentence is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    return sentence


def practice_card(
    connection: sqlite3.Connection,
    view: ViewRecord,
    phrase: PhraseRecord,
    now: datetime,
    zone: ZoneInfo,
) -> PracticeCard:
    if view.view_token is None or view.kind is None or view.stage is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    sentence = view_sentence(connection, view)
    puzzle = stage_puzzles(sentence, view.stage)[view.puzzle_index or 0]
    revealed = bool(view.revealed)
    answer = returns = None
    if revealed:
        days = return_days(connection, zone, phrase, now) if view.stage == "recall" else None
        returns = RatingReturnDays(**days) if days else None
        answer = CardAnswer(
            target=phrase.target,
            text=sentence.text,
            parts=text_parts(sentence),
            explanation=phrase.explanation,
            detailed_explanation=phrase.detailed_explanation,
            usage_contexts=json.loads(phrase.contexts_json),
            reference_url=reference_url(sentence),
        )
    return PracticeCard(
        view_token=view.view_token,
        phrase_id=phrase.id,
        sentence_id=sentence.id,
        mode=view_mode(view),
        kind=view.kind,
        stage=view.stage,
        revealed=revealed,
        closes_at=next_day_start(zone, now).isoformat(),
        instruction=sentence.instruction,
        prompt=puzzle_prompt(sentence, puzzle),
        hint=puzzle.hints[view.hint_index] if view.hint_index is not None else None,
        answer=answer,
        return_days=returns,
        # Saved takes carry an answer snapshot, so the hidden front withholds them.
        recordings=view_recordings(connection, zone, view.view_token) if revealed else [],
    )
