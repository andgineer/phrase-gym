from typing import Literal

from pydantic import Field

from phrase_gym.contracts.coach_contracts import CoachCorrection
from phrase_gym.contracts.import_contracts import StrictModel
from phrase_gym.contracts.languages import LearningLanguage

MAX_TYPED_LENGTH = 1000
COACH_SOURCE_ID = "phrase-gym-coach"
COACH_SOURCE_LABEL = "Added with Coach"
COACH_LESSON_ID = "added-with-coach"


class CoachRequest(StrictModel):
    text: str = Field(min_length=1, max_length=MAX_TYPED_LENGTH)
    learning_language: LearningLanguage


class CoachSubmission(StrictModel):
    request_id: str
    outcome: Literal["saved", "waiting", "in_library", "rejected"]


class CoachOutcome(StrictModel):
    request_id: str
    text: str
    learning_language: LearningLanguage
    outcome: Literal["corrected", "rejected", "failed"]
    reason: str | None
    correction: CoachCorrection | None


class CoachInbox(StrictModel):
    items: list[CoachOutcome]
