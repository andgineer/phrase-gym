from collections.abc import Sequence
from typing import Annotated

from pydantic import AfterValidator, Field, model_validator

from phrase_gym.contracts.hint_words import task_bases
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.puzzle_levels import not_easier
from phrase_gym.contracts.puzzle_rules import answer_words, require_easier, unfair_hint
from phrase_gym.contracts.sentence_gaps import Part, Span, hidden_spans
from phrase_gym.contracts.strict_model import IDENTITY_PATTERN, StrictModel, distinct
from phrase_gym.contracts.visible_answers import shown_answers

MAX_HIDDEN_PARTS = 6
# A partial form hides letters in every word, so it needs more parts than whole wording does.
MAX_PUZZLE_PARTS = 12
MAX_EASIER_PUZZLES = 4
MAX_HINT_LENGTH = 40


def _short_distinct_hints(values: list[str]) -> list[str]:
    if any(len(value) > MAX_HINT_LENGTH for value in values):
        raise ValueError(f"hints must be at most {MAX_HINT_LENGTH} characters")
    return distinct(values, "hints")


Hints = Annotated[
    list[str],
    Field(min_length=1, max_length=6),
    AfterValidator(_short_distinct_hints),
]


class HiddenPart(StrictModel):
    """Wording of the sentence that the learner recalls, copied from it exactly."""

    text: str = Field(min_length=1, max_length=500)
    # Counted from 1, left to right, when the sentence repeats the wording as a whole word.
    occurrence: int | None = Field(default=None, ge=1)

    def named(self) -> Part:
        return Part(self.text, self.occurrence)


class PuzzlePart(HiddenPart):
    """Hidden wording that can also name letters inside a word, for a partial form."""

    inside_word: bool = False

    def named(self) -> Part:
        return Part(self.text, self.occurrence, self.inside_word)


def spans_of(
    text: str,
    hidden: Sequence[HiddenPart],
    within: Sequence[Span] = (),
) -> list[Span]:
    return hidden_spans(text, [part.named() for part in hidden], within)


class EasierPuzzle(StrictModel):
    """The same sentence and answer with only part of the hidden wording left to recall."""

    hidden: list[PuzzlePart] = Field(min_length=1, max_length=MAX_PUZZLE_PARTS)
    hints: Hints


class ImportSentence(StrictModel):
    """One card: what the learner says, what is hidden from it, and its own support."""

    sentence_id: str = Field(pattern=IDENTITY_PATTERN)
    text: str = Field(min_length=2, max_length=500)
    # Full recall hides the whole target; each easier puzzle hides less of the same wording.
    hidden: list[HiddenPart] = Field(min_length=1, max_length=MAX_HIDDEN_PARTS)
    meaning: str = Field(min_length=1, max_length=300)
    situation: str | None = Field(default=None, min_length=1, max_length=300)
    partner_line: str | None = Field(default=None, min_length=1, max_length=300)
    hints: Hints
    easier: list[EasierPuzzle] = Field(default_factory=list, max_length=MAX_EASIER_PUZZLES)

    def puzzles(self) -> list[tuple[str, list[Span], list[str]]]:
        """Full recall and then every easier puzzle: its place, its gaps and its hints."""
        full = spans_of(self.text, self.hidden)
        return [
            ("", full, self.hints),
            *(
                (f".easier.{index}", spans_of(self.text, puzzle.hidden, full), puzzle.hints)
                for index, puzzle in enumerate(self.easier)
            ),
        ]

    @model_validator(mode="after")
    def puzzles_are_fair(self) -> "ImportSentence":
        full = spans_of(self.text, self.hidden)
        given = self.given_verbs()
        problems = self._hint_problems(full, self.hints, given, full=True)
        seen: list[list[Span]] = []
        for index, puzzle in enumerate(self.easier):
            try:
                spans = spans_of(self.text, puzzle.hidden, full)
                require_easier(self.text, full, spans)
                if spans in seen:
                    raise ValueError("this puzzle repeats an earlier one")
            except ValueError as error:
                problems.append(f"easier.{index}: {error}")
                continue
            seen.append(spans)
            found = self._hint_problems(spans, puzzle.hints, given, full=False)
            problems += [f"easier.{index}: {problem}" for problem in found]
        if problems:
            # An author fixes a sentence in one pass only when every problem is named.
            raise ValueError("; ".join(problems))
        return self

    def _hint_problems(
        self,
        spans: list[Span],
        hints: list[str],
        given: frozenset[str],
        *,
        full: bool,
    ) -> list[str]:
        return [
            problem
            for hint in hints
            for problem in unfair_hint(
                self.text,
                spans,
                hint,
                () if full and "+" not in hint else given,
            )
        ]

    def front_problems(self, language: LearningLanguage) -> list[str]:
        """What needs the language to judge, because its small words give nothing away."""
        beside = {
            "meaning": self.meaning,
            "situation": self.situation,
            "partner line": self.partner_line,
        }
        full = spans_of(self.text, self.hidden)
        given = self.given_verbs()
        problems = shown_answers(self.text, full, beside, language, full=True)
        for index, puzzle in enumerate(self.easier):
            spans = spans_of(self.text, puzzle.hidden, full)
            found = shown_answers(self.text, spans, beside, language, full=False)
            levels = (full, self.hints), (spans, puzzle.hints)
            found += not_easier(self.text, *levels, given, language)
            problems += [f"easier.{index}: {problem}" for problem in found]
        return problems

    def given_verbs(self) -> frozenset[str]:
        """Base verbs that a hint such as “enjoy + cook” states as the task."""
        answer = [
            word.letters for word in answer_words(self.text, spans_of(self.text, self.hidden))
        ]
        easier = [hint for puzzle in self.easier for hint in puzzle.hints]
        return frozenset().union(
            *(task_bases(hint, answer, full=True) for hint in self.hints),
            *(task_bases(hint, answer, full=False) for hint in easier),
        )
