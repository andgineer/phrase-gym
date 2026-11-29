from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from phrase_gym.contracts.languages import LearningLanguage, MeaningLanguage
from phrase_gym.contracts.search_terms import search_key

IDENTITY_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
MAX_PACKAGE_PHRASES = 50
MAX_HINT_LENGTH = 40
MAX_CONTEXT_LENGTH = 60


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Cue(StrictModel):
    situation: str = Field(min_length=1, max_length=500)
    partner_line: str | None = Field(default=None, min_length=1, max_length=300)


class ImportCue(Cue):
    # Authored cues need a real context; a basic Coach cue may be a short partial form.
    situation: str = Field(min_length=5, max_length=500)


def _distinct(values: list[str], label: str) -> list[str]:
    if any(not value.strip() for value in values):
        raise ValueError(f"{label} cannot be empty")
    folded = [value.casefold() for value in values]
    if len(folded) != len(set(folded)):
        raise ValueError(f"{label} must be distinct")
    return values


class ImportPhrase(StrictModel):
    item_id: str = Field(pattern=IDENTITY_PATTERN)
    text: str = Field(min_length=2, max_length=500)
    # An accurate short translation such as Russian «яд» is complete help without padding.
    explanation: str = Field(min_length=1, max_length=1000)
    cues: list[ImportCue] = Field(min_length=1, max_length=3)
    recall_hints: list[str] = Field(min_length=2, max_length=6)
    usage_contexts: list[str] = Field(min_length=1, max_length=6)
    detailed_explanation: str | None = Field(default=None, max_length=2000)

    @field_validator("cues")
    @classmethod
    def cues_are_distinct(cls, cues: list[ImportCue]) -> list[ImportCue]:
        _distinct([cue.situation for cue in cues], "cue situations")
        return cues

    @field_validator("recall_hints")
    @classmethod
    def hints_are_short_and_distinct(cls, values: list[str]) -> list[str]:
        if any(len(value) > MAX_HINT_LENGTH for value in values):
            raise ValueError(f"recall hints must be at most {MAX_HINT_LENGTH} characters")
        return _distinct(values, "recall hints")

    @field_validator("usage_contexts")
    @classmethod
    def contexts_are_short_and_distinct(cls, values: list[str]) -> list[str]:
        if any(len(value) > MAX_CONTEXT_LENGTH for value in values):
            raise ValueError(f"usage contexts must be at most {MAX_CONTEXT_LENGTH} characters")
        return _distinct(values, "usage contexts")

    @model_validator(mode="after")
    def hints_do_not_repeat_the_answer(self) -> "ImportPhrase":
        answer = search_key(self.text)
        if any(search_key(hint) == answer for hint in self.recall_hints):
            raise ValueError("recall hints cannot repeat the complete phrase")
        return self


class ImportLesson(StrictModel):
    lesson_id: str = Field(pattern=IDENTITY_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    phrases: list[ImportPhrase] = Field(min_length=1, max_length=MAX_PACKAGE_PHRASES)


class PhrasePackage(StrictModel):
    format: Literal["phrase-gym.package"]
    version: Literal[3]
    package_id: str = Field(pattern=IDENTITY_PATTERN)
    source_id: str = Field(pattern=IDENTITY_PATTERN)
    source_label: str = Field(min_length=1, max_length=200)
    source_link: HttpUrl | None = None
    learning_language: LearningLanguage
    # Cue glosses and short help; checked against the learner's translation choice on import.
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
    references: dict[str, str]


class ImportStatus(StrictModel):
    package_id: str
    status: Literal["pending", "preparing", "added", "error"]
    error: str | None = None
    added_count: int | None = None
