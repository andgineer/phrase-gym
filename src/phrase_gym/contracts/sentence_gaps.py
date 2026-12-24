import re
from collections.abc import Sequence

from phrase_gym.contracts.search_terms import search_key

GAP = "__________"
WRITTEN_GAP = re.compile(r"_{2,}")
# An apostrophe joins one word, so hiding part of "I'm" is a partial form.
WORD = re.compile(r"\w+(?:['’]\w+)*")
PREFIX_LETTERS = 3

Span = tuple[int, int]


def _occurrences(text: str, part: str) -> tuple[list[int], list[int]]:
    """Starts of the part as whole words, and starts inside longer words."""
    starts = [found.start() for found in re.finditer(f"(?={re.escape(part)})", text)]
    inside = [start for start in starts if cuts_word(text, (start, start + len(part)))]
    return [start for start in starts if start not in inside], inside


def cuts_word(text: str, span: Span) -> bool:
    """Whether the span leaves part of a word visible right beside it."""
    return any(word.start() < edge < word.end() for word in WORD.finditer(text) for edge in span)


def _start(text: str, part: str, occurrence: int | None) -> int:
    if not WORD.search(part):
        raise ValueError(f"hidden part “{part}” has no word to recall")
    whole, inside = _occurrences(text, part)
    if not whole + inside:
        raise ValueError(f"hidden part “{part}” does not occur in “{text}”")
    # "the" means the word itself; letters inside a word are meant only when no whole word matches.
    meant = whole or inside
    if occurrence is None and len(meant) > 1:
        raise ValueError(
            f"hidden part “{part}” occurs {len(meant)} times in “{text}”; give its occurrence",
        )
    starts = whole + inside
    if occurrence is not None and occurrence > len(starts):
        raise ValueError(f"hidden part “{part}” has no occurrence {occurrence} in “{text}”")
    return starts[(occurrence or 1) - 1]


def described(text: str, span: Span) -> tuple[str, int | None]:
    """The part and occurrence that name this span."""
    part = text[span[0] : span[1]]
    whole, inside = _occurrences(text, part)
    starts = whole + inside
    return part, starts.index(span[0]) + 1 if len(starts) > 1 else None


def hidden_spans(text: str, parts: Sequence[tuple[str, int | None]]) -> list[Span]:
    """Where each hidden part stands in the text; parts that do not describe real gaps raise."""
    if WRITTEN_GAP.search(text):
        raise ValueError("text must be the complete spoken sentence, without a gap")
    if not parts:
        raise ValueError("a sentence needs at least one hidden part")
    spans: list[Span] = []
    for part, occurrence in parts:
        start = _start(text, part, occurrence)
        if spans and start <= spans[-1][1]:
            raise ValueError(
                f"hidden part “{part}” must come after the previous one in “{text}”, "
                "with visible text or a space between them",
            )
        spans.append((start, start + len(part)))
    return spans


def masked(text: str, spans: Sequence[Span]) -> str:
    """The text with every hidden span blanked, or _ per letter of a partial form."""
    partial = any(cuts_word(text, span) for span in spans)
    shown, position = "", 0
    for start, end in spans:
        # A constant gap does not give away the length of the wording.
        blank = re.sub(r"\S", "_", text[start:end]) if partial else GAP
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
