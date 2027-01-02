from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.strict_model import StrictModel
from phrase_gym.server.facts_contracts import PracticeFacts, PracticeToday
from phrase_gym.server.practice_contracts import (
    CompletionReceipt,
    PracticeProgress,
    PracticeState,
)


class EntryCounts(StrictModel):
    """What the practice entry shows once this step is saved."""

    language: LearningLanguage
    lesson_id: str | None
    today: PracticeToday
    facts: PracticeFacts


class CompletionResult(StrictModel):
    receipt: CompletionReceipt
    replayed: bool
    state: PracticeState | None
    counts: EntryCounts | None


class GradeSkippedResult(StrictModel):
    receipt: CompletionReceipt
    progress: PracticeProgress
    counts: EntryCounts
