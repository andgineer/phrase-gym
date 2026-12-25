import random
import sqlite3
from dataclasses import dataclass
from uuid import uuid4

from phrase_gym.server.contracts import CardKind, Stage
from phrase_gym.server.learning_steps import choose_sentence, is_repeated_miss
from phrase_gym.server.practice_views import view_sentence
from phrase_gym.server.puzzles import (
    PuzzleChoice,
    easier_puzzle,
    full_recall,
    sentence_puzzles,
)
from phrase_gym.server.records import PhraseRecord, SentenceRecord, ViewRecord
from phrase_gym.server.sentences import phrase_sentences


@dataclass(frozen=True, slots=True)
class Appearance:
    kind: CardKind
    stage: Stage
    practice: bool = False
    # Leaves no trace for the next due visit unless its grade changes the schedule.
    rehearsal: bool = False
    # The view whose step was just finished; the same sentence goes on.
    after: ViewRecord | None = None


def next_appearance(
    phrase: PhraseRecord,
    *,
    practice: bool = False,
    rehearsal: bool = False,
) -> Appearance:
    kind: CardKind = "recall" if phrase.studied_at else "new"
    return Appearance(kind, phrase.next_stage, practice, rehearsal)


def _hint_text(sentence: SentenceRecord, chosen: PuzzleChoice) -> str | None:
    if chosen.hint is None:
        return None
    return sentence_puzzles(sentence)[chosen.puzzle].hints[chosen.hint]


def _remember(
    connection: sqlite3.Connection,
    sentence: SentenceRecord,
    chosen: PuzzleChoice | None,
) -> None:
    connection.execute(
        "UPDATE phrases SET last_sentence_id=? WHERE id=?",
        (sentence.id, sentence.phrase_id),
    )
    if chosen is None:
        return
    hint = _hint_text(sentence, chosen)
    connection.execute("UPDATE sentences SET last_hint=? WHERE id=?", (hint, sentence.id))
    if chosen.puzzle:
        connection.execute(
            "UPDATE sentences SET last_easier_puzzle=?, last_easier_hint=? WHERE id=?",
            (chosen.puzzle, hint, sentence.id),
        )


def remember_recall(connection: sqlite3.Connection, view: ViewRecord) -> None:
    """Counts what led to a grade that changed the schedule, a rehearsal included."""
    sentence = view_sentence(connection, view)
    if view.easier_index is not None:
        easier = PuzzleChoice(view.easier_index, view.easier_hint_index)
        _remember(connection, sentence, easier)
    _remember(connection, sentence, PuzzleChoice(view.puzzle_index or 0, view.hint_index))


def _choose_puzzle(
    phrase: PhraseRecord,
    stage: Stage,
    sentence: SentenceRecord,
    previous_hint: str | None,
    rng: random.Random,
) -> PuzzleChoice | None:
    if stage == "discover":
        return None
    if stage == "recall":
        return full_recall(sentence, rng, previous_hint)
    repeated = is_repeated_miss(phrase)
    return easier_puzzle(sentence, rng, previous_hint, other_support=repeated)


def show_phrase(
    connection: sqlite3.Connection,
    phrase: PhraseRecord,
    appearance: Appearance,
    rng: random.Random,
) -> None:
    sentences = phrase_sentences(connection, phrase.id)
    after = appearance.after
    if after is None:
        sentence = choose_sentence(sentences, phrase, appearance.stage, rng)
        last = next((item for item in sentences if item.id == phrase.last_sentence_id), None)
        previous_hint = last.last_hint if last else None
    else:
        sentence = view_sentence(connection, after)
        finished = PuzzleChoice(after.puzzle_index or 0, after.hint_index)
        previous_hint = _hint_text(sentence, finished)
    chosen = _choose_puzzle(phrase, appearance.stage, sentence, previous_hint, rng)
    if not appearance.rehearsal:
        _remember(connection, sentence, chosen)
    easier = after if after and after.stage == "reconstruct" else None
    # Every appearance gets a fresh token, even when the same phrase is shown again.
    connection.execute(
        "UPDATE current_view SET phrase_id=?, sentence_id=?, view_token=?, kind=?, stage=?, "
        "practice=?, revealed=?, puzzle_index=?, hint_index=?, easier_index=?, "
        "easier_hint_index=? WHERE language=?",
        (
            phrase.id,
            sentence.id,
            str(uuid4()),
            appearance.kind,
            appearance.stage,
            int(appearance.practice),
            # A full example has nothing to reveal.
            int(chosen is None),
            None if chosen is None else chosen.puzzle,
            None if chosen is None else chosen.hint,
            None if easier is None else easier.puzzle_index,
            None if easier is None else easier.hint_index,
            phrase.language,
        ),
    )
