import json
import random
from collections.abc import Sequence
from dataclasses import dataclass

from phrase_gym.contracts.sentence_gaps import Span, masked
from phrase_gym.server.contracts import Prompt, Stage
from phrase_gym.server.practice_contracts import TextPart
from phrase_gym.server.records import SentenceRecord


@dataclass(frozen=True, slots=True)
class Puzzle:
    spans: list[Span]
    hints: list[str]


FULL_EXAMPLE = Puzzle([], [])


@dataclass(frozen=True, slots=True)
class PuzzleChoice:
    """Positions in the sentence's stored puzzles, which never change once published."""

    puzzle: int
    hint: int | None


def easier_puzzles(sentence: SentenceRecord) -> list[Puzzle]:
    return [Puzzle(item["hidden"], item["hints"]) for item in json.loads(sentence.easier_json)]


def sentence_puzzles(sentence: SentenceRecord) -> list[Puzzle]:
    """Full recall first, then the easier puzzles."""
    full = Puzzle(json.loads(sentence.hidden_json), json.loads(sentence.hints_json))
    return [full, *easier_puzzles(sentence)]


def stage_puzzles(sentence: SentenceRecord, stage: Stage) -> list[Puzzle]:
    return [FULL_EXAMPLE] if stage == "discover" else sentence_puzzles(sentence)


def has_other_support(sentence: SentenceRecord) -> bool:
    """Whether its easier puzzles can help in more than one way."""
    return sum(max(len(puzzle.hints), 1) for puzzle in easier_puzzles(sentence)) > 1


def choose[T](rng: random.Random, options: Sequence[T], *avoid: T | None) -> T:
    """A random option, away from the avoided ones where possible; the first matters most."""
    for unwanted in (avoid, avoid[:1]):
        if fresh := [option for option in options if option not in unwanted]:
            return rng.choice(fresh)
    return rng.choice(options)


def full_recall(
    sentence: SentenceRecord,
    rng: random.Random,
    previous_hint: str | None,
) -> PuzzleChoice:
    hints = sentence_puzzles(sentence)[0].hints
    if not hints:
        return PuzzleChoice(0, None)
    return PuzzleChoice(0, hints.index(choose(rng, hints, previous_hint, sentence.last_hint)))


def easier_puzzle(
    sentence: SentenceRecord,
    rng: random.Random,
    previous_hint: str | None,
    *,
    other_support: bool = False,
) -> PuzzleChoice:
    """An easier puzzle; a sentence without one always asks for full recall."""
    puzzles = sentence_puzzles(sentence)
    positions = list(range(1, len(puzzles)))
    if not positions:
        return full_recall(sentence, rng, previous_hint)
    last = sentence.last_easier_puzzle
    if other_support:
        positions = [at for at in positions if at != last] or positions
    # Two puzzles can share their only hint, so a fresh hint matters more than a fresh gap.
    fresh = [at for at in positions if set(puzzles[at].hints) - {previous_hint}]
    puzzle = choose(rng, fresh or positions, last)
    hints = puzzles[puzzle].hints
    if not hints:
        return PuzzleChoice(puzzle, None)
    avoid = [previous_hint, sentence.last_easier_hint]
    if other_support and puzzle == last:
        # The same gaps help differently only with a hint they have not had last time.
        avoid.reverse()
    return PuzzleChoice(puzzle, hints.index(choose(rng, hints, *avoid)))


def puzzle_prompt(sentence: SentenceRecord, puzzle: Puzzle) -> Prompt:
    """The front of the card, derived from the spoken text so that it can never disagree."""
    return Prompt(
        text=masked(sentence.text, puzzle.spans),
        meaning=sentence.meaning,
        situation=sentence.situation,
        partner_line=sentence.partner_line,
    )


def text_parts(sentence: SentenceRecord) -> list[TextPart]:
    """The spoken text, with the wording that full recall hides told apart."""
    parts, position = [], 0
    for start, end in json.loads(sentence.hidden_json):
        parts.append(TextPart(text=sentence.text[position:start], target=False))
        parts.append(TextPart(text=sentence.text[start:end], target=True))
        position = end
    parts.append(TextPart(text=sentence.text[position:], target=False))
    return [part for part in parts if part.text]
