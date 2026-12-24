from typing import Annotated, Literal

from pydantic import Field

from phrase_gym.contracts.import_contracts import StrictModel
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import CardKind, PracticeMode, Prompt, SavedRecording

Rating = Literal["not_yet", "effort", "got_it", "easy"]
Outcome = Literal["not_yet", "effort", "got_it", "easy", "skipped"]
OperationId = Annotated[str, Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]


class CardAnswer(StrictModel):
    # The whole item, which other sentences also practise; the text is this card's sentence.
    target: str
    text: str
    explanation: str
    detailed_explanation: str | None
    usage_contexts: list[str]
    reference_url: str


class RatingReturnDays(StrictModel):
    not_yet: int
    effort: int
    got_it: int
    easy: int


class PracticeCard(StrictModel):
    view_token: str
    phrase_id: str
    sentence_id: str
    mode: PracticeMode
    kind: CardKind
    revealed: bool
    # A generic task line for basic Coach cards; an authored meaning explains itself.
    instruction: str | None
    prompt: Prompt
    hint_available: bool
    hint: str | None
    answer: CardAnswer | None
    # Null when another grade on this learning day would not reschedule the phrase.
    return_days: RatingReturnDays | None
    recordings: list[SavedRecording]


class PracticeProgress(StrictModel):
    due_completed: int
    due_allowance: int
    new_completed: int
    new_allowance: int


class PracticeState(StrictModel):
    card: PracticeCard | None
    progress: PracticeProgress
    message: str | None


class OpenDaily(StrictModel):
    language: LearningLanguage
    lesson_id: str | None = Field(default=None, max_length=100)


class ViewAction(StrictModel):
    view_token: str = Field(min_length=8, max_length=100)
    phrase_id: str = Field(min_length=8, max_length=100)


class ViewOperation(ViewAction):
    operation_id: OperationId


class CompletionRequest(ViewAction):
    completion_id: OperationId
    outcome: Outcome


class GradeSkippedRequest(StrictModel):
    completion_id: OperationId
    rating: Rating


class CompletionReceipt(StrictModel):
    completion_id: str
    phrase_id: str
    sentence_id: str
    learning_date: str
    mode: PracticeMode
    kind: CardKind
    rating: Rating | None
    skipped: bool
    fsrs_updated: bool


class CompletionResult(StrictModel):
    receipt: CompletionReceipt
    replayed: bool
    state: PracticeState | None


class GradeSkippedResult(StrictModel):
    receipt: CompletionReceipt
    progress: PracticeProgress


class OpenExtra(StrictModel):
    operation_id: OperationId
    language: LearningLanguage
    lesson_id: str | None = Field(default=None, max_length=100)


class ExtraReceipt(StrictModel):
    operation_id: str
    learning_date: str
    due_target: int
    new_target: int


class ExtraResult(StrictModel):
    receipt: ExtraReceipt
    replayed: bool
    state: PracticeState | None


class OpenPhrasePractice(StrictModel):
    phrase_id: str = Field(min_length=1, max_length=100)
