import re

from pydantic import ValidationError

from phrase_gym.coach.hint_checks import contains_words, words
from phrase_gym.coach.messages import Message, message
from phrase_gym.coach.misspelling import typed_form
from phrase_gym.coach.preparation_cli import PreparationError
from phrase_gym.contracts.coach_contracts import BasicCard, CoachCorrection
from phrase_gym.contracts.sentence_contracts import PuzzlePart
from phrase_gym.contracts.sentence_gaps import (
    WRITTEN_GAP,
    Span,
    cuts_word,
    described,
    masked,
    realizes,
    shows_target,
)
from phrase_gym.contracts.word_text import is_mark, marks_as_letters

LETTERS = re.compile(r"[^\W\d_]+")
WORD_CHAR = r"[\w'’\-]"
TARGET_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
TAIL_LETTER_WORD = 4
SHORT_ALONE = 3
LONG_WORD = 7


def contains_target(text: str, target: str) -> bool:
    return bool(words(target) and contains_words(text, words(target)))


def _gap(source: str, span: str, target: str) -> list[Span] | None:
    if not realizes(span, target):
        return None
    pattern = re.compile(rf"(?<!{WORD_CHAR}){re.escape(span)}(?!{WORD_CHAR})")
    matches = [found for found in pattern.finditer(source) if not cuts_word(source, found.span())]
    if len(matches) != 1:
        return None
    before, after = matches[0].span()
    # A gap over the whole source leaves nothing to recall from, so a partial form serves better.
    if not any(character.isalpha() for character in source[:before] + source[after:]):
        return None
    gap = [(before, after)]
    return None if shows_target(masked(source, gap), target) else gap


def gapped(source: str | None, target: str, span: str = "") -> list[Span] | None:
    """Where the source realizes the target, even inflected, when a gap there conceals it."""
    if not source or WRITTEN_GAP.search(source):
        return None
    return (_gap(source, span, target) if span.strip() else None) or _gap(source, target, target)


def _concealed(length: int, alone: bool) -> Span:
    """The inner letters that the partial form of a word this long hides."""
    # A one-letter word shows only its slot; showing it would show the whole word.
    if length < 2:  # noqa: PLR2004
        return 0, 1
    # A lone short word fits too many words by its first letter alone, as S__ for See.
    tail_from = SHORT_ALONE if alone else TAIL_LETTER_WORD
    if length >= LONG_WORD:
        head, tail = min(3, length // 3), 2
    else:
        head, tail = 1, 1 if length >= tail_from else 0
    return head, length - tail


def partial_form(target: str) -> list[Span]:
    """The letters each word hides in place, such as o_ t__ f___e; empty when nothing is left."""
    lettered = marks_as_letters(target)
    words_found = list(TARGET_WORD.finditer(lettered))
    spans = []
    for word in words_found:
        # An accent stays with its letter, so only the letters themselves are counted.
        edges = [at for at in range(*word.span()) if not is_mark(target[at])] + [word.end()]
        if len(edges) == 1:
            continue
        start, end = _concealed(len(edges) - 1, alone=len(words_found) == 1)
        spans += [run.span() for run in LETTERS.finditer(lettered, edges[start], edges[end])]
    return spans if LETTERS.search(masked(target, spans)) else []


def _partial_gap(text: str, gap: list[Span]) -> list[Span]:
    """The letters to hide in place of whole gaps, so the same sentence is easier to complete."""
    return [
        (start + first, start + last)
        for start, end in gap
        for first, last in partial_form(text[start:end])
    ]


def _parts(text: str, spans: list[Span]) -> list[PuzzlePart]:
    return [
        PuzzlePart(text=part.text, occurrence=part.occurrence, inside_word=part.inside_word)
        for part in (described(text, span) for span in spans)
    ]


def _instruction(target: str, native_language: str) -> str | None:
    """Asks for all of a partial form, unless that wording would name the target itself."""
    keys: list[Message] = ["whole_instruction", "instruction"]
    instructions = [message(key, native_language) for key in keys]
    return next((text for text in instructions if not contains_target(text, target)), None)


def basic_card(
    target: str,
    original: str,
    source: str | None,
    native_language: str,
    span: str = "",
) -> BasicCard | None:
    """Wording practice from the confirmed target; None when no gap can conceal the answer."""
    if source and original != target and typed_form(original, target).search(source):
        # The card would reveal and speak the misspelling, so the target is practised alone.
        source = None
    gap = gapped(source, target, span)
    spans = gap or partial_form(target)
    instruction = None if gap else _instruction(target, native_language)
    if not spans or not (gap or instruction):
        return None
    text = source if gap and source else target
    correction = (
        CoachCorrection(original=original, corrected=target) if original != target else None
    )
    return BasicCard(
        target=target,
        text=text,
        hidden=_parts(text, spans),
        easier=_parts(text, _partial_gap(text, spans)) if gap else [],
        instruction=instruction,
        correction=correction,
    )


def confirmed_card(
    target: str,
    original: str,
    source: str | None,
    span: str,
    native_language: str,
) -> BasicCard:
    """Basic practice for a confirmed target; when none fits, the reason is a decision."""
    # A source too long for a card still leaves the target to practise on its own.
    for candidate in [source, None] if source else [None]:
        try:
            card = basic_card(target, original, candidate, native_language, span)
        except ValidationError as error:
            if all(problem["type"] == "string_too_long" for problem in error.errors()):
                continue
            card = None
        if card is None:
            raise PreparationError(message("no_safe_cue", native_language), retry_helps=False)
        return card
    raise PreparationError(message("too_long", native_language), retry_helps=False)
