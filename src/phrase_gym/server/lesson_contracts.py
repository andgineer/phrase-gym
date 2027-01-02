from typing import Annotated, Literal

from pydantic import Field

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.strict_model import StrictModel
from phrase_gym.server.contracts import CleanupStatus


class LessonOption(StrictModel):
    id: str
    title: str
    source_label: str


class ExistingLesson(StrictModel):
    kind: Literal["existing"]
    lesson_id: str = Field(min_length=1, max_length=80)


class NewLesson(StrictModel):
    kind: Literal["new"]
    name: str = Field(min_length=1, max_length=200)


LessonDestination = Annotated[ExistingLesson | NewLesson, Field(discriminator="kind")]


class PhraseMove(StrictModel):
    lesson_id: str = Field(min_length=1, max_length=80)


class LessonDeletion(StrictModel):
    confirmation: str | None = Field(default=None, max_length=64)


class LessonPhraseCount(StrictModel):
    language: LearningLanguage
    count: int


class LessonDeletionPreview(StrictModel):
    outcome: Literal["confirm"] = "confirm"
    title: str
    counts: list[LessonPhraseCount]
    confirmation: str


class LessonDeletionResult(StrictModel):
    outcome: Literal["deleted"] = "deleted"
    title: str
    phrase_ids: list[str]
    reference_urls: list[str]
    cleanup: CleanupStatus
