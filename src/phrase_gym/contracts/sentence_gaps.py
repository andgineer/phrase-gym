import re
from collections.abc import Sequence
from typing import NamedTuple

from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.word_text import is_mark, marks_as_letters

GAP = "__________"
WRITTEN_GAP = re.compile(r"_{2,}")
# An apostrophe joins one word, so hiding part of "I'm" is a partial form.
WORD = re.compile(r"\w+(?:['’]\w+)*")
PREFIX_LETTERS = 3

Span = tuple[int, int]


class Part(NamedTuple):
    """Wording to hide and which of its places in the text is meant, counted from 1."""

    text: str
    occurrence: int | None = None
    # Names letters that also stand as a whole word, such as "in" of "mind" in "keep in mind".
    inside_word: bool = False


def _splits_letter(text: str, span: Span) -> bool:
    return any(0 < edge < len(text) and is_mark(text[edge]) for edge in span)


def cuts_word(text: str, span: Span) -> bool:
    """Whether the span leaves part of a word visible right beside it."""
    words = WORD.finditer(marks_as_letters(text))
    return any(word.start() < edge < word.end() for word in words for edge in span)


def _places(text: str, part: str) -> tuple[list[int], list[int]]:
    """Starts of the part as whole words, and starts inside longer words, left to right."""
    starts = [found.start() for found in re.finditer(f"(?={re.escape(part)})", text)]
    if not starts:
        raise ValueError(f"hidden part “{part}” does not occur in “{text}”")
    clean = [start for start in starts if not _splits_letter(text, (start, start + len(part)))]
    if not clean:
        raise ValueError(f"hidden part “{part}” separates a letter from its accent in “{text}”")
    inside = [start for start in clean if cuts_word(text, (start, start + len(part)))]
    return [start for start in clean if start not in inside], inside


def _within(starts: list[int], length: int, spans: Sequence[Span]) -> list[int]:
    return [at for at in starts if any(start <= at and at + length <= end for start, end in spans)]


def _start(text: str, part: Part, within: Sequence[Span]) -> int:
    wording, occurrence, inside_word = part
    if not WORD.search(wording):
        raise ValueError(f"hidden part “{wording}” has no word to recall")
    whole, inside = _places(text, wording)
    if occurrence is None and within:
        # The "ing" of "during" is no candidate when only "talking" is hidden.
        near = [_within(starts, len(wording), within) for starts in (whole, inside)]
        if any(near):
            whole, inside = near
    # "the" means the word itself; letters inside a word are meant only when no whole word matches.
    meant = inside if inside_word else whole or inside
    kind = "as a whole word " if meant is whole else "inside a longer word "
    if not meant or (occurrence or 1) > len(meant):
        raise ValueError(
            f"hidden part “{wording}” occurs {kind}{len(meant)} time(s) in “{text}”, "
            f"so it has no occurrence {occurrence or 1}",
        )
    if occurrence is None and len(meant) > 1:
        raise ValueError(
            f"hidden part “{wording}” occurs {kind}{len(meant)} time(s) in “{text}”; "
            "give its occurrence",
        )
    return meant[(occurrence or 1) - 1]


def described(text: str, span: Span) -> Part:
    """The part that names this span."""
    wording = text[span[0] : span[1]]
    whole, inside = _places(text, wording)
    places = whole if span[0] in whole else inside
    return Part(
        wording,
        places.index(span[0]) + 1 if len(places) > 1 else None,
        inside_word=bool(whole) and places is inside,
    )


def hidden_spans(text: str, parts: Sequence[Part], within: Sequence[Span] = ()) -> list[Span]:
    """Where each hidden part stands in the text; parts that do not describe real gaps raise.

    Parts of an easier puzzle are looked for *within* the wording that full recall hides.
    """
    if WRITTEN_GAP.search(text):
        raise ValueError("text must be the complete spoken sentence, without a gap")
    if not parts:
        raise ValueError("a sentence needs at least one hidden part")
    spans: list[Span] = []
    for part in parts:
        start = _start(text, part, within)
        if spans and start <= spans[-1][1]:
            raise ValueError(
                f"hidden part “{part.text}” must come after the previous one in “{text}”, "
                "with visible text or a space between them",
            )
        spans.append((start, start + len(part.text)))
    return spans


def _slots(wording: str) -> str:
    # An accent belongs to its letter, so it takes no slot of its own.
    return re.sub(r"\S", "_", "".join(letter for letter in wording if not is_mark(letter)))


def masked(text: str, spans: Sequence[Span]) -> str:
    """The text with every hidden span blanked, or _ per letter of a partial form."""
    partial = any(cuts_word(text, span) for span in spans)
    shown, position = "", 0
    for start, end in spans:
        # A constant gap does not give away the length of the wording.
        blank = _slots(text[start:end]) if partial else GAP
        shown += text[position:start] + blank
        position = end
    return shown + text[position:]


def hidden_wording(text: str, spans: Sequence[Span]) -> str:
    return " ".join(text[start:end] for start, end in spans)


def _words(text: str) -> list[str]:
    return search_key(text).split()


def _realizes(found: list[str], wanted: list[str]) -> bool:
    # An inflected form keeps each word's first letter: came/come, took/take, got/get.
    return (
        bool(wanted)
        and len(found) == len(wanted)
        and all(a == b or a[0] == b[0] for a, b in zip(found, wanted, strict=True))
    )


def realizes(span: str, target: str) -> bool:
    """Whether a sentence span can be a form of the target, such as came up with."""
    return _realizes(_words(span), _words(target))


def _shared_prefix(a: str, b: str) -> bool:
    length = min(PREFIX_LETTERS, len(a), len(b))
    return a[:length] == b[:length]


def shows_target(text: str, target: str) -> bool:
    """Whether the text still shows the target or a recognizable form of it, such as comes up."""
    found, wanted = _words(text), _words(target)
    for start in range(len(found) - len(wanted) + 1):
        window = found[start : start + len(wanted)]
        if not _realizes(window, wanted):
            continue
        pairs = list(zip(window, wanted, strict=True))
        if any(a == b for a, b in pairs) or all(_shared_prefix(a, b) for a, b in pairs):
            return True
    return False
