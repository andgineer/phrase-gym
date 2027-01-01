from copy import copy
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field, create_model, field_validator, model_validator

from phrase_gym.contracts.coach_contracts import CoachProvider, CoachSpeechBackend
from phrase_gym.contracts.languages import LearningLanguage, MeaningLanguage, NativeLanguage
from phrase_gym.contracts.strict_model import StrictModel

PAGE_LIMIT = 100
MAX_DAILY_LIMIT = 500
# A seven-day target would turn one missed day into a lost week.
MAX_WEEKLY_TARGET = 6
PracticeMode = Literal["daily", "extra", "practice"]
CardKind = Literal["new", "recall"]
# Only a recall is graded; the steps before it teach the item.
Stage = Literal["discover", "reconstruct", "recall"]
ReturnPace = Literal["often", "balanced", "rarely"]
# Take identities become file names: no separators or dots, and lowercase so that IDs differing
# only by case cannot share a file on case-insensitive filesystems.
STORED_ID_PATTERN = r"^[a-z0-9][a-z0-9_-]{7,99}$"


class Prompt(StrictModel):
    """The front of a card: the sentence with its gaps, and the support beside it."""

    text: str
    meaning: str | None
    situation: str | None
    partner_line: str | None


class RecordingUpload(StrictModel):
    id: str = Field(pattern=STORED_ID_PATTERN)
    phrase_id: str = Field(pattern=STORED_ID_PATTERN)
    # The sentence the learner was shown while speaking, however late the upload arrives.
    sentence_id: str = Field(pattern=STORED_ID_PATTERN)
    view_token: str = Field(pattern=STORED_ID_PATTERN)
    mode: PracticeMode
    kind: CardKind
    # A take that waited in the browser since before the learning steps names none.
    stage: Stage = "recall"
    prompt: Prompt
    hint: str | None = Field(default=None, max_length=100)
    captured_at: str = Field(min_length=10, max_length=64)
    mime_type: str = Field(min_length=3, max_length=100)
    duration_ms: int | None = Field(default=None, ge=0, le=3_600_000)
    complete: bool
    capture_settings: dict[str, str | int | float | bool] = Field(default_factory=dict)
    audio_base64: str

    @field_validator("captured_at")
    @classmethod
    def captured_at_has_timezone(cls, value: str) -> str:
        if datetime.fromisoformat(value).tzinfo is None:
            raise ValueError("captured_at must include a timezone")
        return value


# The learner keeps English and Serbian inside the language; others start with native help.
TRANSLATION_DEFAULTS: dict[str, bool] = {"en": False, "sr": False}


class Settings(StrictModel):
    native_language: NativeLanguage
    learning_timezone: str = Field(min_length=1, max_length=64)
    # Whether each learning language's meaning layer is in the native language.
    translation: dict[LearningLanguage, bool]
    daily_due_limit: int = Field(ge=0, le=MAX_DAILY_LIMIT)
    daily_new_limit: int = Field(ge=0, le=MAX_DAILY_LIMIT)
    return_pace: ReturnPace
    autoplay_reference_on_reveal: bool = False
    weekly_target: Annotated[int, Field(ge=1, le=MAX_WEEKLY_TARGET)] | None
    weekly_target_paused: bool
    coach_provider: CoachProvider
    coach_speech_backend: CoachSpeechBackend = "auto"

    @model_validator(mode="after")
    def some_practice_is_allowed(self) -> "Settings":
        if not self.daily_due_limit and not self.daily_new_limit:
            raise ValueError("daily due and new limits cannot both be zero")
        return self

    @model_validator(mode="after")
    def pause_needs_a_target(self) -> "Settings":
        # Normalized rather than rejected so that an already stored document still loads.
        if self.weekly_target is None:
            self.weekly_target_paused = False
        return self

    def translates(self, language: LearningLanguage) -> bool:
        return self.translation.get(language, TRANSLATION_DEFAULTS.get(language, True))

    def meaning_language(self, language: LearningLanguage) -> MeaningLanguage:
        return self.native_language if self.translates(language) else language


def _omittable_fields(model: type[StrictModel]) -> dict[str, Any]:
    fields = {}
    for name, field in model.model_fields.items():
        omittable = copy(field)
        omittable.default = None
        # The generated client would otherwise require every field that publishes a default.
        omittable.json_schema_extra = lambda schema: schema.pop("default", None)
        fields[name] = (field.annotation, omittable)
    return fields


SettingsChange = create_model("SettingsChange", __base__=StrictModel, **_omittable_fields(Settings))


class LanguageUse(StrictModel):
    language: LearningLanguage
    name: str
    phrase_count: int
    waiting_requests: int


class LanguageChoice(StrictModel):
    language: LearningLanguage
    name: str


class LanguageLine(StrictModel):
    shown: list[LearningLanguage]
    # The shown languages, then hidden ones that keep phrases, lessons or Coach requests.
    languages: list[LanguageUse]
    catalog: list[LanguageChoice]


class ReturnPaceChoice(StrictModel):
    pace: ReturnPace
    first_month_returns: int
    first_year_returns: int


class RecordingReceipt(StrictModel):
    id: str
    byte_length: int
    sha256: str
    complete: bool


class SavedRecording(StrictModel):
    id: str
    captured_at: str
    learning_date: str
    mime_type: str
    duration_ms: int | None
    complete: bool
    byte_length: int
    url: str
    mode: PracticeMode
    kind: CardKind
    stage: Stage
    prompt: Prompt
    hint: str | None
    answer: str


class PracticeCounts(StrictModel):
    phrase_count: int
    due_count: int
    new_count: int
    next_due: str | None


class LessonChoice(PracticeCounts):
    id: str
    title: str
    source_label: str


class LessonPage(StrictModel):
    items: list[LessonChoice]
    next_offset: int | None
    all_lessons: PracticeCounts
    selected: LessonChoice | None


class PhraseSummary(StrictModel):
    id: str
    target: str
    # The first sentence that matches the search, so a result shows why it was found.
    text: str
    usage_contexts: list[str]
    lesson_title: str


class PhrasePage(StrictModel):
    items: list[PhraseSummary]
    next_offset: int | None


class SentenceDetails(StrictModel):
    id: str
    text: str
    reference_url: str


class PhraseDetails(StrictModel):
    id: str
    target: str
    sentences: list[SentenceDetails]
    explanation: str
    detailed_explanation: str | None
    usage_contexts: list[str]
    lesson_id: str
    lesson_title: str
    source_label: str | None
    source_link: str | None
    studied: bool
    due_date: str | None


class RecordingPage(StrictModel):
    items: list[SavedRecording]
    next_offset: int | None


class CleanupStatus(StrictModel):
    pending: int
    error: str | None


class DeletionResult(StrictModel):
    deleted_text: str
    cleanup: CleanupStatus
