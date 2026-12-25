from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from phrase_gym.contracts.hint_words import task_bases
from phrase_gym.contracts.languages import LearningLanguage, MeaningLanguage
from phrase_gym.contracts.puzzle_rules import (
    answer_words,
    require_easier,
    shown_answers,
    unfair_hint,
)
from phrase_gym.contracts.sentence_gaps import Part, Span, hidden_spans
from phrase_gym.contracts.word_text import folded

IDENTITY_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
MAX_PACKAGE_PHRASES = 50
MAX_ITEM_SENTENCES = 6
MAX_HIDDEN_PARTS = 6
# A partial form hides letters in every word, so it needs more parts than whole wording does.
MAX_PUZZLE_PARTS = 12
MAX_EASIER_PUZZLES = 4
MAX_HINT_LENGTH = 40
MAX_CONTEXT_LENGTH = 60


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _distinct(values: list[str], label: str) -> list[str]:
    if any(not value.strip() for value in values):
        raise ValueError(f"{label} cannot be empty")
    if len(values) != len({folded(value) for value in values}):
        raise ValueError(f"{label} must be distinct")
    return values


def _short_distinct_hints(values: list[str]) -> list[str]:
    if any(len(value) > MAX_HINT_LENGTH for value in values):
        raise ValueError(f"hints must be at most {MAX_HINT_LENGTH} characters")
    return _distinct(values, "hints")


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


def spans_of(text: str, hidden: Sequence[HiddenPart]) -> list[Span]:
    return hidden_spans(text, [part.named() for part in hidden])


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

    @model_validator(mode="after")
    def puzzles_are_fair(self) -> "ImportSentence":
        full = spans_of(self.text, self.hidden)
        given = self.given_verbs()
        problems = self._puzzle_problems(full, self.hints, given, full=True)
        seen: list[list[Span]] = []
        for index, puzzle in enumerate(self.easier):
            try:
                spans = spans_of(self.text, puzzle.hidden)
                require_easier(self.text, full, spans)
                if spans in seen:
                    raise ValueError("this puzzle repeats an earlier one")
            except ValueError as error:
                problems.append(f"easier.{index}: {error}")
                continue
            seen.append(spans)
            found = self._puzzle_problems(spans, puzzle.hints, given, full=False)
            problems += [f"easier.{index}: {problem}" for problem in found]
        if problems:
            # An author fixes a sentence in one pass only when every problem is named.
            raise ValueError("; ".join(problems))
        return self

    def _puzzle_problems(
        self,
        spans: list[Span],
        hints: list[str],
        given: frozenset[str],
        *,
        full: bool,
    ) -> list[str]:
        beside = {
            "meaning": self.meaning,
            "situation": self.situation,
            "partner line": self.partner_line,
        }
        problems = shown_answers(self.text, spans, beside, full=full)
        return problems + [
            problem
            for hint in hints
            for problem in unfair_hint(
                self.text,
                spans,
                hint,
                () if full and "+" not in hint else given,
            )
        ]

    def given_verbs(self) -> frozenset[str]:
        """Base verbs that a full-recall hint such as “enjoy + cook” states as the task."""
        answer = [
            word.letters for word in answer_words(self.text, spans_of(self.text, self.hidden))
        ]
        return frozenset().union(*(task_bases(hint, answer) for hint in self.hints))


class ImportPhrase(StrictModel):
    """One learning item: a word sense, construction or chunk with its sentence cards."""

    item_id: str = Field(pattern=IDENTITY_PATTERN)
    target: str = Field(min_length=1, max_length=200)
    # An accurate short translation such as Russian «яд» is complete help without padding.
    explanation: str = Field(min_length=1, max_length=1000)
    sentences: list[ImportSentence] = Field(min_length=1, max_length=MAX_ITEM_SENTENCES)
    usage_contexts: list[str] = Field(min_length=1, max_length=6)
    detailed_explanation: str | None = Field(default=None, max_length=2000)

    @field_validator("sentences")
    @classmethod
    def sentences_are_distinct(cls, sentences: list[ImportSentence]) -> list[ImportSentence]:
        _distinct([sentence.text for sentence in sentences], "sentence texts")
        identities = [sentence.sentence_id for sentence in sentences]
        if len(identities) != len(set(identities)):
            raise ValueError("sentence_id values must be unique within a phrase")
        return sentences

    @field_validator("usage_contexts")
    @classmethod
    def contexts_are_short_and_distinct(cls, values: list[str]) -> list[str]:
        if any(len(value) > MAX_CONTEXT_LENGTH for value in values):
            raise ValueError(f"usage contexts must be at most {MAX_CONTEXT_LENGTH} characters")
        return _distinct(values, "usage contexts")


class ImportLesson(StrictModel):
    lesson_id: str = Field(pattern=IDENTITY_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    phrases: list[ImportPhrase] = Field(min_length=1, max_length=MAX_PACKAGE_PHRASES)


class PhrasePackage(StrictModel):
    format: Literal["phrase-gym.package"]
    version: Literal[4]
    package_id: str = Field(pattern=IDENTITY_PATTERN)
    source_id: str = Field(pattern=IDENTITY_PATTERN)
    source_label: str = Field(min_length=1, max_length=200)
    source_link: HttpUrl | None = None
    learning_language: LearningLanguage
    # Meaning cues and short help; checked against the learner's translation choice on import.
    meaning_language: MeaningLanguage
    lessons: list[ImportLesson] = Field(min_length=1, max_length=20)

    @field_validator("lessons")
    @classmethod
    def identities_are_unique(cls, lessons: list[ImportLesson]) -> list[ImportLesson]:
        lesson_ids = [lesson.lesson_id for lesson in lessons]
        if len(lesson_ids) != len(set(lesson_ids)):
            raise ValueError("lesson_id values must be unique within a package")
        item_ids = [phrase.item_id for lesson in lessons for phrase in lesson.phrases]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("phrase item_id values must be unique within a package")
        if len(item_ids) > MAX_PACKAGE_PHRASES:
            raise ValueError(f"a package may contain at most {MAX_PACKAGE_PHRASES} phrases")
        return lessons

    def phrases(self) -> list[tuple[ImportLesson, ImportPhrase]]:
        return [(lesson, phrase) for lesson in self.lessons for phrase in lesson.phrases]


class ImportRequest(StrictModel):
    package: PhrasePackage
    # Base64 WAV bytes for every sentence, by item_id and then sentence_id.
    references: dict[str, dict[str, str]]


class ImportStatus(StrictModel):
    package_id: str
    status: Literal["pending", "preparing", "added", "error"]
    error: str | None = None
    added_count: int | None = None
