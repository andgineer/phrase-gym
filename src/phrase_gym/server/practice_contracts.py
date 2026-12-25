from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from phrase_gym.contracts.import_contracts import StrictModel
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import CardKind, PracticeMode, Prompt, SavedRecording, Stage

Rating = Literal["not_yet", "effort", "got_it", "easy"]
# Continue finishes a learning step, which has no grade.
Outcome = Literal["not_yet", "effort", "got_it", "easy", "skipped", "continued"]
OperationId = Annotated[str, Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]


class TextPart(StrictModel):
    # The spaces around the target belong to the neighbouring parts.
    text: Annotated[str, StringConstraints(strip_whitespace=False)]
    target: bool


class CardAnswer(StrictModel):
    # The whole item, which other sentences also practise; the text is this card's sentence.
    target: str
    text: str
    # The same sentence, split so that the wording to learn can stand out.
    parts: list[TextPart]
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
    stage: Stage
    revealed: bool
    # The end of the learning day, after which the card can no longer be acted on.
    closes_at: str
    # Tells a basic Coach card's partial form apart: the whole wording is spoken.
    instruction: str | None
    prompt: Prompt
    # Null on a full example and on a basic Coach card, which has no authored clue.
    hint: str | None
    answer: CardAnswer | None
    # Null on an ungraded step, or when a grade today would not reschedule the phrase.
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
    # Receipts saved before the learning steps belong to graded cards.
    stage: Stage = "recall"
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
