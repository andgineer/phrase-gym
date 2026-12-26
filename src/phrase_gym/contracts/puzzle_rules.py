import re
from collections.abc import Collection, Sequence
from typing import NamedTuple

from phrase_gym.contracts.hint_words import ELLIPSIS, SEPARATORS, hint_tokens, letters
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_gaps import WORD, WRITTEN_GAP, Span, hidden_wording
from phrase_gym.contracts.word_text import marks_as_letters

# A shortened hint that hides less than this share of a word or answer gives it away.
MIN_HIDDEN_SHARE = 0.25
# Longer undotted letters inside a word are part of it; shorter ones are words such as "it".
MIN_INNER_PART = 4


class AnswerWord(NamedTuple):
    """A word that a puzzle hides, wholly or in part."""

    text: str
    letters: str
    hidden: frozenset[int]
    # Where the word stands in the sentence, which tells the same word in two puzzles.
    start: int

    @property
    def cut(self) -> bool:
        return len(self.hidden) < len(self.letters)


def _words(text: str, spans: Sequence[Span]) -> list[Span]:
    # A gap that ends after an apostrophe hides an elided word whole: "besoin d'" before "aide".
    elided = {end for _, end in spans if text[end - 1] in "'’"}
    found = []
    for word in WORD.finditer(marks_as_letters(text)):
        cuts = sorted(at for at in elided if word.start() < at < word.end())
        found += zip([word.start(), *cuts], [*cuts, word.end()], strict=True)
    return found


def answer_words(text: str, spans: Sequence[Span]) -> list[AnswerWord]:
    found = []
    for opening, closing in _words(text, spans):
        hidden: set[int] = set()
        for start, end in spans:
            first, last = max(start, opening), min(end, closing)
            if first < last:
                before = len(letters(text[opening:first]))
                hidden |= set(range(before, before + len(letters(text[first:last]))))
        if hidden:
            wording = text[opening:closing]
            found.append(AnswerWord(wording, letters(wording), frozenset(hidden), opening))
    return found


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
    return " ".join(
        text[opening:closing]
        for opening, closing in _words(text, spans)
        if any(start < closing and opening < end for start, end in spans)
    )


def _places(token: str, wording: str) -> set[int]:
    """Which letters of the wording a hint word shows."""
    if not ELLIPSIS.search(token):
        shown = letters(token)
        start = wording.find(shown) if len(shown) >= MIN_INNER_PART else -1
        if shown == wording:
            start = 0
        return set(range(start, start + len(shown))) if start >= 0 else set()
    pieces = [letters(piece) for piece in ELLIPSIS.split(token)]
    pattern = ".*".join(f"({re.escape(piece)})" if piece else "" for piece in pieces)
    found = re.fullmatch(pattern, wording)
    groups = range(1, found.re.groups + 1) if found else ()
    return {at for group in groups if found for at in range(*found.span(group))}


def _shown(token: str, word: AnswerWord) -> set[int]:
    places = _places(token, word.letters)
    if word.cut:
        # Beside “auf______” a hint can also continue the visible letters, as “ste…” does.
        start = min(word.hidden)
        rest = "".join(word.letters[at] for at in sorted(word.hidden))
        if len(rest) == max(word.hidden) - start + 1:
            places |= {start + at for at in _places(token, rest)}
    return places & word.hidden


def shown_letters(
    words: Sequence[AnswerWord],
    hint: str,
    bases: Collection[str],
) -> tuple[list[set[int]], list[bool]]:
    """The hidden letters a hint shows of each word, and whether it shortens that word."""
    shown: list[set[int]] = [set() for _ in words]
    shortened = [False for _ in words]
    for token in hint_tokens(hint):
        fresh = [
            set()
            if not word.cut and letters(token) in bases
            else _shown(token, word) - shown[index]
            for index, word in enumerate(words)
        ]
        best = max(range(len(words)), key=lambda index: len(fresh[index]))
        if fresh[best]:
            shown[best] |= fresh[best]
            shortened[best] |= letters(token) != words[best].letters or bool(ELLIPSIS.search(token))
    return shown, shortened


def _revealed(words: list[AnswerWord], hint: str, bases: Collection[str]) -> list[str]:
    shown, shortened = shown_letters(words, hint, bases)
    problems = [
        f"hints cannot complete “{word.text}”: “{hint}”"
        for word, places, short in zip(words, shown, shortened, strict=True)
        if (word.cut or short)
        and len(word.hidden) - len(places) < len(word.hidden) * MIN_HIDDEN_SHARE
    ]
    total = sum(len(word.hidden) for word in words)
    left = total - sum(map(len, shown))
    if not problems and (not left or (any(shortened) and left < total * MIN_HIDDEN_SHARE)):
        problems = [f"hints cannot show nearly the whole hidden wording: “{hint}”"]
    return problems


def _spelled_in_pieces(
    words: Sequence[AnswerWord],
    hint: str,
    bases: Collection[str],
) -> str | None:
    """A hidden word that whole pieces such as “cook + ing” or “fen ce” put together."""
    tokens = hint_tokens(hint)
    if bases and "ing" in map(letters, tokens):
        return "…ing"
    # Dots promise missing letters, so the initials “a… s…” do not spell the word “as”.
    pieces = [" " if ELLIPSIS.search(token) else letters(token) for token in tokens]
    runs = {
        "".join(pieces[start:end])
        for start in range(len(pieces))
        for end in range(start + 2, len(pieces) + 1)
    }
    return next((word.text for word in words if word.letters in runs), None)


def _starts_later(words: Sequence[AnswerWord], hint: str) -> bool:
    """Opening letters such as “Sch…” read as the start of the answer “der Schlüssel”."""
    opening = SEPARATORS.sub(" ", hint).split()
    pieces = ELLIPSIS.split(opening[0]) if opening else []
    if len(pieces) < 2:  # noqa: PLR2004
        return False
    start = letters(pieces[0])
    return (
        bool(start)
        and not words[0].letters.startswith(start)
        and any(not word.cut and word.letters.startswith(start) for word in words[1:])
    )


def unfair_hint(
    text: str,
    spans: Sequence[Span],
    hint: str,
    bases: Collection[str] = (),
) -> list[str]:
    """A hint leaves something to recall, in whatever order it lists the hidden words."""
    if WRITTEN_GAP.search(hint):
        return [f"hints cannot contain a gap: “{hint}”"]
    shown = set(search_key(hint).split())
    answers = (hidden_wording(text, spans), complete_words(text, spans))
    if any(set(search_key(answer).split()) <= shown for answer in answers):
        return [f"hints cannot repeat the complete hidden wording: “{hint}”"]
    words = answer_words(text, spans)
    spelled = _spelled_in_pieces(words, hint, bases)
    if spelled:
        return [f"hints cannot spell out “{spelled}” in pieces: “{hint}”"]
    problems = _revealed(words, hint, bases)
    if _starts_later(words, hint):
        problems.append(
            f"hints that open with first letters start at “{words[0].text}”, "
            f"the first hidden word: “{hint}”",
        )
    return problems
