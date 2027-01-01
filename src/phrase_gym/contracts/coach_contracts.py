from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from phrase_gym.contracts.import_contracts import ImportPhrase
from phrase_gym.contracts.languages import LearningLanguage, NativeLanguage
from phrase_gym.contracts.puzzle_rules import require_easier
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_contracts import PuzzlePart, spans_of
from phrase_gym.contracts.sentence_gaps import (
    Span,
    cuts_word,
    hidden_wording,
    masked,
    realizes,
    shows_target,
)
from phrase_gym.contracts.strict_model import IDENTITY_PATTERN, StrictModel

CoachProvider = Literal["autodetect", "codex", "claude", "gemini-free"]
BASIC_SENTENCE = "s1"


class CoachWork(StrictModel):
    package_id: str
    text: str
    learning_language: LearningLanguage
    native_language: NativeLanguage
    translation: bool


class CoachClaim(CoachWork):
    """Claimed work with the preparation choices in effect when Coach claimed it."""

    # Coach can be upgraded before its server, which may still send retired fields.
    model_config = ConfigDict(extra="ignore")

    provider: CoachProvider


class CoachCorrection(StrictModel):
    original: str = Field(min_length=1, max_length=200)
    corrected: str = Field(min_length=1, max_length=200)


class BasicCard(StrictModel):
    """Wording practice for a confirmed target, without authored meaning or examples."""

    target: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=500)
    hidden: list[PuzzlePart] = Field(min_length=1)
    # The same gap with some letters shown; a card that is already a partial form has none.
    easier: list[PuzzlePart] = Field(default_factory=list)
    # Only a partial form needs telling that the whole wording is spoken.
    instruction: str | None = Field(default=None, min_length=1, max_length=200)
    correction: CoachCorrection | None = None

    def spans(self) -> list[Span]:
        return spans_of(self.text, self.hidden)

    def easier_spans(self) -> list[Span]:
        return spans_of(self.text, self.easier) if self.easier else []

    @model_validator(mode="after")
    def gaps_conceal_the_target(self) -> "BasicCard":
        spans = self.spans()
        visible = masked(self.text, spans)
        target = search_key(self.target)
        if target in search_key(visible) or target in search_key(self.instruction or ""):
            raise ValueError("the visible text and instruction must conceal the target")
        if self.easier:
            require_easier(self.text, spans, self.easier_spans())
        if any(cuts_word(self.text, span) for span in spans):
            if target not in search_key(self.text):
                raise ValueError("a partial form must belong to the target")
        elif not realizes(hidden_wording(self.text, spans), self.target) or shows_target(
            visible,
            self.target,
        ):
            raise ValueError("the hidden wording must be a form of the target")
        if self.correction and self.correction.corrected != self.target:
            raise ValueError("a correction must end in the confirmed target")
        return self


class CoachResult(StrictModel):
    result_id: str = Field(pattern=IDENTITY_PATTERN)
    phrase: ImportPhrase | None = None
    basic: BasicCard | None = None
    # A prepared phrase card's own correction of the input into its studied target; a basic card
    # carries its correction itself.
    correction: CoachCorrection | None = None
    # Base64 WAV bytes by sentence_id; a basic card's only sentence is BASIC_SENTENCE.
    references: dict[str, str]

    @model_validator(mode="after")
    def one_card(self) -> "CoachResult":
        if (self.phrase is None) == (self.basic is None):
            raise ValueError("a result carries either phrase or basic")
        if self.correction and self.phrase is None:
            raise ValueError("only a phrase result carries a separate correction")
        if self.correction and self.correction.original == self.correction.corrected:
            raise ValueError("a correction must change the wording")
        if (
            self.correction
            and self.phrase
            and search_key(self.correction.corrected) not in search_key(self.phrase.target)
        ):
            raise ValueError("the corrected wording must be the target or whole words of it")
        return self

    def corrected(self) -> CoachCorrection | None:
        return self.basic.correction if self.basic else self.correction


class CoachFailure(StrictModel):
    error: str = Field(min_length=1, max_length=1000)
    # False records a language decision about the input rather than a service failure.
    retry_helps: bool = True
