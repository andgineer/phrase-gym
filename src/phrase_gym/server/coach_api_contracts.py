from typing import Literal

from pydantic import Field

from phrase_gym.contracts.coach_contracts import CoachCorrection
from phrase_gym.contracts.import_contracts import StrictModel
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.lesson_contracts import LessonDestination

MAX_TYPED_LENGTH = 1000


class CoachRequest(StrictModel):
    text: str = Field(min_length=1, max_length=MAX_TYPED_LENGTH)
    learning_language: LearningLanguage
    destination: LessonDestination


class CoachSubmission(StrictModel):
    request_id: str
    outcome: Literal["saved", "waiting", "in_library", "rejected"]
    lesson_id: str | None


class CoachOutcome(StrictModel):
    request_id: str
    text: str
    learning_language: LearningLanguage
    outcome: Literal["corrected", "rejected", "failed"]
    reason: str | None
    needs_lesson: bool
    correction: CoachCorrection | None


class CoachInbox(StrictModel):
    items: list[CoachOutcome]
    pending: int
