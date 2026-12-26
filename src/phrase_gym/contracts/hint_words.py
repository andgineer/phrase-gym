import re
from collections.abc import Sequence

from phrase_gym.contracts.word_text import folded, marks_as_letters

ELLIPSIS = re.compile(r"\.\.\.|…")
SEPARATORS = re.compile(r"[/,·+]")
# A noun follows an article, so "morn" is no base form of "the morning".
ARTICLES = frozenset(["a", "an", "the"])
MIN_BASE = 2


def letters(text: str) -> str:
    comparable = folded(text)
    lettered = marks_as_letters(comparable)
    return "".join(
        shown for shown, letter in zip(comparable, lettered, strict=True) if letter.isalpha()
    )


def hint_tokens(hint: str) -> list[str]:
    return [token for token in SEPARATORS.sub(" ", hint).split() if letters(token)]


def _takes_ing(base: str, form: str) -> bool:
    stems = [base, base + base[-1]]
    if base.endswith("ie"):
        stems.append(f"{base[:-2]}y")
    elif base.endswith("e"):
        stems.append(base[:-1])
    return form in {f"{stem}ing" for stem in stems}


def _names_another_word(hint: str, answer: Sequence[str]) -> bool:
    """Whether the hint also gives a word of the answer, whole or as in “e… + cook”."""
    for token in hint_tokens(hint):
        start = letters(ELLIPSIS.split(token)[0])
        whole = not ELLIPSIS.search(token)
        if start and any(word == start if whole else word.startswith(start) for word in answer):
            return True
    return False


def task_bases(hint: str, answer: Sequence[str], *, full: bool) -> frozenset[str]:
    """Verbs that “enjoy + cook” gives as the task itself when the answer is “enjoy cooking”.

    An easier puzzle shows the rest of the answer, so there “cook” alone states the task.
    """
    given = {letters(token) for token in hint_tokens(hint) if not ELLIPSIS.search(token)}
    if full and ("+" not in hint or not _names_another_word(hint, answer)):
        return frozenset()
    forms = [
        form
        for before, form in zip(answer, answer[1:], strict=False)
        if before not in ARTICLES and form not in given
    ]
    return frozenset(
        base
        for base in given
        if len(base) >= MIN_BASE and any(_takes_ing(base, form) for form in forms)
    )
