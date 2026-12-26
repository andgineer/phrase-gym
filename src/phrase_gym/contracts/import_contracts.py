from typing import Literal

from pydantic import Field, HttpUrl, field_validator, model_validator

from phrase_gym.contracts.languages import LearningLanguage, MeaningLanguage
from phrase_gym.contracts.sentence_contracts import ImportSentence
from phrase_gym.contracts.strict_model import IDENTITY_PATTERN, StrictModel, distinct

MAX_PACKAGE_PHRASES = 50
MAX_ITEM_SENTENCES = 6
MAX_CONTEXT_LENGTH = 60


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
        distinct([sentence.text for sentence in sentences], "sentence texts")
        identities = [sentence.sentence_id for sentence in sentences]
        if len(identities) != len(set(identities)):
            raise ValueError("sentence_id values must be unique within a phrase")
        return sentences

    @field_validator("usage_contexts")
    @classmethod
    def contexts_are_short_and_distinct(cls, values: list[str]) -> list[str]:
        if any(len(value) > MAX_CONTEXT_LENGTH for value in values):
            raise ValueError(f"usage contexts must be at most {MAX_CONTEXT_LENGTH} characters")
        return distinct(values, "usage contexts")

    def front_problems(self, language: LearningLanguage) -> list[str]:
        return [
            f"sentences.{index}: {problem}"
            for index, sentence in enumerate(self.sentences)
            for problem in sentence.front_problems(language)
        ]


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

    @model_validator(mode="after")
    def fronts_are_fair(self) -> "PhrasePackage":
        problems = [
            f"lessons.{at}.phrases.{number}.{problem}"
            for at, lesson in enumerate(self.lessons)
            for number, phrase in enumerate(lesson.phrases)
            for problem in phrase.front_problems(self.learning_language)
        ]
        if problems:
            raise ValueError("; ".join(problems))
        return self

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
