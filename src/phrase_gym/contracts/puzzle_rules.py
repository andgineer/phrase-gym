from collections.abc import Sequence

from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_gaps import WORD, WRITTEN_GAP, Span, hidden_wording
from phrase_gym.contracts.word_text import marks_as_letters


def _hidden_letters(text: str, spans: Sequence[Span]) -> set[int]:
    lettered = marks_as_letters(text)
    return {at for start, end in spans for at in range(start, end) if lettered[at].isalnum()}


def require_easier(text: str, full: Sequence[Span], easier: Sequence[Span]) -> None:
    """An easier puzzle has the same answer as full recall but shows some of its letters."""
    hidden, whole = _hidden_letters(text, easier), _hidden_letters(text, full)
    if not hidden <= whole:
        raise ValueError("an easier puzzle can hide only wording that full recall hides")
    if hidden == whole:
        raise ValueError("an easier puzzle must leave part of the hidden wording visible")


def complete_words(text: str, spans: Sequence[Span]) -> str:
    """Every word that a span hides, even when only some of its letters are hidden."""
    words = WORD.finditer(marks_as_letters(text))
    return " ".join(
        text[word.start() : word.end()]
        for word in words
        if any(start < word.end() and word.start() < end for start, end in spans)
    )


def require_fair_hint(text: str, spans: Sequence[Span], hint: str) -> None:
    """A hint leaves something to recall, in whatever order it lists the hidden words."""
    if WRITTEN_GAP.search(hint):
        raise ValueError(f"hints cannot contain a gap: “{hint}”")
    shown = set(search_key(hint).split())
    answers = (hidden_wording(text, spans), complete_words(text, spans))
    if any(set(search_key(answer).split()) <= shown for answer in answers):
        raise ValueError(f"hints cannot repeat the complete hidden wording: “{hint}”")
