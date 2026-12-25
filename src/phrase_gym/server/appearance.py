import random
import sqlite3
from dataclasses import dataclass
from uuid import uuid4

from phrase_gym.server.contracts import CardKind, Stage
from phrase_gym.server.learning_steps import choose_sentence, is_repeated_miss
from phrase_gym.server.puzzles import (
    PuzzleChoice,
    easier_puzzle,
    full_recall,
    sentence_puzzles,
)
from phrase_gym.server.records import PhraseRecord, SentenceRecord
from phrase_gym.server.sentences import phrase_sentences


@dataclass(frozen=True, slots=True)
class Appearance:
    kind: CardKind
    stage: Stage
    practice: bool = False


def next_appearance(phrase: PhraseRecord, *, practice: bool = False) -> Appearance:
    return Appearance("recall" if phrase.studied_at else "new", phrase.next_stage, practice)


def _remember_puzzle(
    connection: sqlite3.Connection,
    sentence: SentenceRecord,
    chosen: PuzzleChoice,
) -> None:
    hints = sentence_puzzles(sentence)[chosen.puzzle].hints
    hint = None if chosen.hint is None else hints[chosen.hint]
    connection.execute("UPDATE sentences SET last_hint=? WHERE id=?", (hint, sentence.id))
    if chosen.puzzle:
        connection.execute(
            "UPDATE sentences SET last_easier_puzzle=?, last_easier_hint=? WHERE id=?",
            (chosen.puzzle, hint, sentence.id),
        )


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
    sentence = choose_sentence(sentences, phrase, appearance.stage, rng)
    last = next((item for item in sentences if item.id == phrase.last_sentence_id), None)
    previous_hint = last.last_hint if last else None
    chosen = _choose_puzzle(phrase, appearance.stage, sentence, previous_hint, rng)
    connection.execute(
        "UPDATE phrases SET last_sentence_id=? WHERE id=?",
        (sentence.id, phrase.id),
    )
    if chosen is not None:
        _remember_puzzle(connection, sentence, chosen)
    # Every appearance gets a fresh token, even when the same phrase is shown again.
    connection.execute(
        "UPDATE current_view SET phrase_id=?, sentence_id=?, view_token=?, kind=?, stage=?, "
        "practice=?, revealed=?, puzzle_index=?, hint_index=? WHERE language=?",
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
            phrase.language,
        ),
    )
