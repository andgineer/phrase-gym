from typing import Literal

from pydantic import Field

from phrase_gym.contracts.coach_contracts import CoachCorrection
from phrase_gym.contracts.import_contracts import StrictModel
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.lesson_contracts import LessonDestination

MAX_TYPED_LENGTH = 1000
REQUEST_ID_PATTERN = r"^coach-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


class CoachRequest(StrictModel):
    # Fresh for each deliberate Send; reused only to repeat a send whose response was lost.
    request_id: str = Field(pattern=REQUEST_ID_PATTERN)
    text: str = Field(min_length=1, max_length=MAX_TYPED_LENGTH)
    learning_language: LearningLanguage
    destination: LessonDestination
    # A failed request whose material this send resubmits to another lesson.
    replaces: str | None = Field(default=None, max_length=80)
    # Repeats an unanswered send: acknowledged from its live work, never queued anew.
    replay: bool = False


class CoachSubmission(StrictModel):
    request_id: str
    lesson_id: str | None


class CoachOutcome(StrictModel):
    request_id: str
    text: str
    learning_language: LearningLanguage
    outcome: Literal["corrected", "in_library", "rejected", "failed"]
    reason: str | None
    needs_lesson: bool
    correction: CoachCorrection | None


class CoachInbox(StrictModel):
    items: list[CoachOutcome]
    pending: int
