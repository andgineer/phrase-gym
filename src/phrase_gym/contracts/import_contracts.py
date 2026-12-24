from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from phrase_gym.contracts.languages import LearningLanguage, MeaningLanguage
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_gaps import Span, hidden_spans, hidden_wording

IDENTITY_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
MAX_PACKAGE_PHRASES = 50
MAX_ITEM_SENTENCES = 6
MAX_HIDDEN_PARTS = 6
MAX_HINT_LENGTH = 40
MAX_CONTEXT_LENGTH = 60


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _distinct(values: list[str], label: str) -> list[str]:
    if any(not value.strip() for value in values):
        raise ValueError(f"{label} cannot be empty")
    folded = [value.casefold() for value in values]
    if len(folded) != len(set(folded)):
        raise ValueError(f"{label} must be distinct")
    return values


class HiddenPart(StrictModel):
    """Wording of the sentence that the learner recalls, copied from it exactly."""

    text: str = Field(min_length=1, max_length=500)
    # Which occurrence is meant when the sentence repeats the wording, counted from 1:
    # whole words first, then the same letters inside longer words.
    occurrence: int | None = Field(default=None, ge=1)


def spans_of(text: str, hidden: list[HiddenPart]) -> list[Span]:
    return hidden_spans(text, [(part.text, part.occurrence) for part in hidden])


class ImportSentence(StrictModel):
    """One card: what the learner says, what is hidden from it, and its own support."""

    sentence_id: str = Field(pattern=IDENTITY_PATTERN)
    text: str = Field(min_length=2, max_length=500)
    hidden: list[HiddenPart] = Field(min_length=1, max_length=MAX_HIDDEN_PARTS)
    meaning: str = Field(min_length=1, max_length=300)
    situation: str | None = Field(default=None, min_length=1, max_length=300)
    partner_line: str | None = Field(default=None, min_length=1, max_length=300)
    hints: list[str] = Field(min_length=1, max_length=6)

    @field_validator("hints")
    @classmethod
    def hints_are_short_and_distinct(cls, values: list[str]) -> list[str]:
        if any(len(value) > MAX_HINT_LENGTH for value in values):
            raise ValueError(f"hints must be at most {MAX_HINT_LENGTH} characters")
        return _distinct(values, "hints")

    @model_validator(mode="after")
    def gaps_are_real_and_kept(self) -> "ImportSentence":
        answers = {
            search_key(self.text),
            search_key(hidden_wording(self.text, spans_of(self.text, self.hidden))),
        }
        if any(search_key(hint) in answers for hint in self.hints):
            raise ValueError("hints cannot repeat the complete hidden wording")
        return self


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
