import json
import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import CardKind, PracticeMode
from phrase_gym.server.practice_contracts import (
    CardAnswer,
    PracticeCard,
    RatingReturnDays,
    ViewAction,
)
from phrase_gym.server.puzzles import (
    Support,
    choose,
    choose_puzzle,
    puzzle_prompt,
    sentence_puzzles,
)
from phrase_gym.server.recording_views import view_recordings
from phrase_gym.server.records import (
    PhraseRecord,
    SentenceRecord,
    ShownPhraseRecord,
    ViewRecord,
    fetch_one,
)
from phrase_gym.server.scheduling import return_days
from phrase_gym.server.sentences import (
    find_sentence,
    phrase_sentences,
    reference_url,
)


class PracticeConflictError(ValueError):
    pass


class StaleViewError(PracticeConflictError):
    pass


@dataclass(frozen=True, slots=True)
class Appearance:
    """How a phrase is about to be shown; the caller decides how much support it gets."""

    kind: CardKind
    support: Support
    practice: bool = False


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
    # Pass receipts only support retries and grading within their traversal; another
    # language's traversal keeps its own.
    connection.execute(
        "DELETE FROM operations WHERE kind IN ('pass', 'revealed_pass') AND "
        "json_extract(result_json, '$.phrase_id') NOT IN "
        "(SELECT id FROM phrases WHERE language<>?)",
        (language,),
    )
    connection.execute(
        "INSERT OR REPLACE INTO current_view (language, traversal_id, learning_date, origin, "
        "lesson_id, skipped_json, phrase_id, sentence_id, view_token, kind, practice, revealed, "
        "puzzle_index, hint_index) VALUES (?,?,?,?,?,'[]',NULL,NULL,NULL,NULL,0,0,NULL,NULL)",
        (language, str(uuid4()), day, origin, lesson_id),
    )


def show_phrase(
    connection: sqlite3.Connection,
    phrase: PhraseRecord,
    appearance: Appearance,
    rng: random.Random,
) -> None:
    sentences = phrase_sentences(connection, phrase.id)
    last = next((item for item in sentences if item.id == phrase.last_sentence_id), None)
    # Authors put the clearest sentence first; later visits vary it.
    sentence = choose(rng, sentences, last) if last else sentences[0]
    previous_hint = last.last_hint if last else None
    chosen = choose_puzzle(sentence, appearance.support, rng, previous_hint)
    hints = sentence_puzzles(sentence)[chosen.puzzle].hints
    connection.execute(
        "UPDATE phrases SET last_sentence_id=? WHERE id=?",
        (sentence.id, phrase.id),
    )
    connection.execute(
        "UPDATE sentences SET last_puzzle=?, last_hint=? WHERE id=?",
        (chosen.puzzle, None if chosen.hint is None else hints[chosen.hint], sentence.id),
    )
    # Every appearance gets a fresh token, even when the same phrase is shown again.
    connection.execute(
        "UPDATE current_view SET phrase_id=?, sentence_id=?, view_token=?, kind=?, practice=?, "
        "revealed=0, puzzle_index=?, hint_index=? WHERE language=?",
        (
            phrase.id,
            sentence.id,
            str(uuid4()),
            appearance.kind,
            int(appearance.practice),
            chosen.puzzle,
            chosen.hint,
            phrase.language,
        ),
    )


def clear_phrase(connection: sqlite3.Connection, language: LearningLanguage) -> None:
    connection.execute(
        "UPDATE current_view SET phrase_id=NULL, sentence_id=NULL, view_token=NULL, kind=NULL, "
        "practice=0, revealed=0, puzzle_index=NULL, hint_index=NULL WHERE language=?",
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
) -> PracticeCard:
    if view.view_token is None or view.kind is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    sentence = view_sentence(connection, view)
    puzzle = sentence_puzzles(sentence)[view.puzzle_index or 0]
    revealed = bool(view.revealed)
    answer = returns = None
    if revealed:
        days = return_days(connection, phrase, now)
        returns = RatingReturnDays(**days) if days else None
        answer = CardAnswer(
            target=phrase.target,
            text=sentence.text,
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
        revealed=revealed,
        instruction=sentence.instruction,
        prompt=puzzle_prompt(sentence, puzzle),
        hint=puzzle.hints[view.hint_index] if view.hint_index is not None else None,
        answer=answer,
        return_days=returns,
        # Saved takes carry an answer snapshot, so the hidden front withholds them.
        recordings=view_recordings(connection, view.view_token) if revealed else [],
    )
