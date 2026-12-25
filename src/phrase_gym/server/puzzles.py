import json
import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from phrase_gym.contracts.sentence_gaps import Span, masked
from phrase_gym.server.contracts import CardKind, Prompt
from phrase_gym.server.records import SentenceRecord

Support = Literal["easier", "full"]
# Until learning steps ask for their own support, a first meeting gets the gentler puzzle.
USUAL_SUPPORT: dict[CardKind, Support] = {"new": "easier", "recall": "full"}


@dataclass(frozen=True, slots=True)
class Puzzle:
    spans: list[Span]
    hints: list[str]


@dataclass(frozen=True, slots=True)
class PuzzleChoice:
    """Positions in the sentence's stored puzzles, which never change once published."""

    puzzle: int
    hint: int | None


def sentence_puzzles(sentence: SentenceRecord) -> list[Puzzle]:
    """Full recall first, then the easier puzzles."""
    easier = [Puzzle(item["hidden"], item["hints"]) for item in json.loads(sentence.easier_json)]
    return [Puzzle(json.loads(sentence.hidden_json), json.loads(sentence.hints_json)), *easier]


def choose[T](rng: random.Random, options: Sequence[T], *avoid: T | None) -> T:
    """A random option, away from the avoided ones where possible; the first matters most."""
    for unwanted in (avoid, avoid[:1]):
        if fresh := [option for option in options if option not in unwanted]:
            return rng.choice(fresh)
    return rng.choice(options)


def choose_puzzle(
    sentence: SentenceRecord,
    support: Support,
    rng: random.Random,
    previous_hint: str | None = None,
) -> PuzzleChoice:
    """A puzzle of this support; a sentence without easier puzzles always asks for full recall."""
    puzzles = sentence_puzzles(sentence)
    positions = range(1, len(puzzles)) if support == "easier" and len(puzzles) > 1 else [0]
    # Two puzzles can share their only hint, so a fresh hint matters more than a fresh gap.
    fresh = [at for at in positions if set(puzzles[at].hints) - {previous_hint}]
    puzzle = choose(rng, fresh or positions, sentence.last_puzzle)
    hints = puzzles[puzzle].hints
    if not hints:
        return PuzzleChoice(puzzle, None)
    hint = choose(rng, hints, previous_hint, sentence.last_hint)
    return PuzzleChoice(puzzle, hints.index(hint))


def puzzle_prompt(sentence: SentenceRecord, puzzle: Puzzle) -> Prompt:
    """The front of the card, derived from the spoken text so that it can never disagree."""
    return Prompt(
        text=masked(sentence.text, puzzle.spans),
        meaning=sentence.meaning,
        situation=sentence.situation,
        partner_line=sentence.partner_line,
    )
