import re
from dataclasses import dataclass, field

from phrase_gym.coach.check_words import FUNCTION_WORDS
from phrase_gym.contracts.connecting_words import carries_meaning
from phrase_gym.contracts.hint_words import ELLIPSIS, SEPARATORS, letters
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.puzzle_rules import MIN_HIDDEN_SHARE, MIN_INNER_PART
from phrase_gym.contracts.word_text import folded, marks_as_letters

WORD = re.compile(r"[\w']+")
MIN_WORD_PAIR = 2


def words(text: str) -> list[str]:
    comparable = folded(text).replace("’", "'")
    return [comparable[slice(*word.span())] for word in WORD.finditer(marks_as_letters(comparable))]


def contains_words(text: str, target: list[str]) -> bool:
    found = words(text)
    return any(found[index : index + len(target)] == target for index in range(len(found)))


@dataclass(frozen=True, slots=True)
class HintAnswer:
    """What a puzzle asks for, with the base verbs that its task states."""

    text: str
    language: LearningLanguage
    bases: frozenset[str] = frozenset()

    @property
    def words(self) -> list[str]:
        return [letters(word) for word in words(self.text) if letters(word)]


def _fragment(token: str) -> tuple[re.Pattern[str], int] | None:
    pieces = [letters(piece) for piece in ELLIPSIS.split(token)]
    shown = [piece for piece in pieces if piece]
    if not shown:
        return None
    if len(pieces) == 1:
        # A shortened word counts even without "...", unlike a small word such as "it" within "fit".
        before = ".*" if len(shown[0]) >= MIN_INNER_PART else ""
        pattern = re.compile(f"{before}{re.escape(shown[0])}.*")
        return (pattern, len(shown[0])) if len(shown[0]) > 1 else None
    body = ".+".join(re.escape(piece) for piece in shown)
    pattern = (".+" if not pieces[0] else "") + body + (".+" if not pieces[-1] else "")
    return re.compile(pattern), sum(len(piece) for piece in shown)


def _match(token: str, target: list[str], free: list[int]) -> tuple[int, int] | None:
    whole = letters(token)
    if not ELLIPSIS.search(token):
        found = next((index for index in free if whole and target[index] == whole), None)
        if found is not None:
            return found, len(whole)
    fragment = _fragment(token)
    if fragment is None:
        return None
    pattern, shown = fragment
    for index in free:
        if shown < len(target[index]) and pattern.fullmatch(target[index]):
            return index, shown
    return None


@dataclass
class HintParts:
    whole_words: list[int] = field(default_factory=list)
    shown: int = 0
    companions: list[list[str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    dangling: list[str] = field(default_factory=list)
    states_task: bool = False


def parse_hint(
    field_name: str,
    hint: str,
    answer: HintAnswer,
) -> HintParts:
    parts = HintParts()
    target, language = answer.words, answer.language
    free = list(range(len(target)))
    for chunk in SEPARATORS.split(hint):
        companions: list[str] = []
        tokens = [token for token in chunk.split() if letters(token)]
        for token in tokens:
            if letters(token) in answer.bases and not ELLIPSIS.search(token):
                parts.states_task = "+" in hint
                continue
            matched = _match(token, target, free)
            if matched is None:
                companions.append(token)
                continue
            # Function words right before a target word belong to it ("make a pi...").
            while companions and _bare(companions[-1], language):
                companions.pop()
            word, shown = matched
            free.remove(word)
            parts.shown += shown
            if shown == len(target[word]):
                parts.whole_words.append(word)
            elif shown * 2 > len(target[word]):
                parts.problems.append(
                    f"{field_name}: “{token}” shows {shown} of the {len(target[word])} "
                    "letters of a target word; show at most half",
                )
        parts.companions.append(companions)
        if tokens and companions and tokens[-1] == companions[-1] and _bare(tokens[-1], language):
            parts.dangling.append(" ".join(companions))
    return parts


def misplaced_fragments(field_name: str, hint: str, wording: str) -> list[str]:
    """Shortened words whose dots promise another word, such as “steh...” for aufstehen."""
    answer = [letters(word) for word in words(wording)]
    problems = []
    for token in SEPARATORS.sub(" ", hint).split():
        fragment = _fragment(token) if ELLIPSIS.search(token) else None
        if fragment is None or any(fragment[0].fullmatch(word) for word in answer):
            continue
        pieces = [letters(piece) for piece in ELLIPSIS.split(token)]
        whole = next((word for word in answer if all(piece in word for piece in pieces)), None)
        if whole:
            problems.append(
                f"{field_name}: “{token}” does not fit “{whole}”; "
                "put the dots on every side where letters are missing",
            )
    return problems


def _bare(token: str, language: LearningLanguage) -> bool:
    return token.casefold().replace("’", "'").strip("'\"") in FUNCTION_WORDS[language]


def hint_problems(
    field_name: str,
    hint: str,
    answer: HintAnswer,
    visible: str,
) -> list[str]:
    target = answer.words
    parts = parse_hint(field_name, hint, answer)
    if parts.states_task:
        # “enjoy + cook” names the words to build from, so only its shortened words are measured.
        return parts.problems
    problems = parts.problems
    for companions in parts.companions:
        companion = words(" ".join(companions))
        shown = contains_words(visible, companion) if companion else False
        if shown and carries_meaning(" ".join(companion), answer.language):
            problems.append(
                f"{field_name}: “{' '.join(companions)}” is already visible on the card",
            )
    problems += [
        f"{field_name}: “{chunk}” ends with the bare word “{chunk.split()[-1]}”; "
        "end on a word that carries meaning"
        for chunk in parts.dangling
    ]
    total = sum(len(word) for word in target)
    if total and total - parts.shown <= total * MIN_HIDDEN_SHARE:
        problems.append(
            f"{field_name}: the hint leaves only {total - parts.shown} of the target's "
            f"{total} letters hidden; keep more than a quarter hidden",
        )
    given = sum(len(target[word]) for word in parts.whole_words)
    if len(parts.whole_words) >= MIN_WORD_PAIR and given * 2 >= total:
        problems.append(
            f"{field_name}: the hint hands over {given} of the target's {total} letters as "
            "complete words; shorten one of them",
        )
    opening = parts.whole_words
    if len(opening) >= MIN_WORD_PAIR and opening == list(range(len(opening))):
        problems.append(
            f"{field_name}: the hint is the target's opening words in order; "
            "anchor on words from different parts of it",
        )
    return problems
