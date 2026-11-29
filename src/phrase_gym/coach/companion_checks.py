from collections.abc import Sequence

from phrase_gym.coach.check_words import MINOR_WORDS
from phrase_gym.coach.hint_checks import (
    GAP_TEXT,
    GLOSS,
    contains_words,
    letters,
    parse_hint,
    words,
)
from phrase_gym.contracts.import_contracts import Cue
from phrase_gym.contracts.languages import LearningLanguage

# Words that are also verb particles ("carry on", "get on", "take over") are left out, because a
# phrasal-verb gloss may legitimately end on one before a prepositional continuation.
FINAL_PREPOSITIONS = frozenset(["about", "of", "for", "to", "with", "at", "by", "from", "into"])
PREPOSITIONS = FINAL_PREPOSITIONS | {"on", "in", "over"}


def _content(companions: list[str], language: LearningLanguage) -> set[str]:
    minor = MINOR_WORDS[language]
    return {word for word in words(" ".join(companions)) if word.strip("'") not in minor}


def _companions(
    hints: list[str],
    target_text: str,
    language: LearningLanguage,
) -> list[list[str]]:
    target = [letters(word) for word in words(target_text) if letters(word)]
    return [
        sum(parse_hint(index, hint, target, language).companions, [])
        for index, hint in enumerate(hints)
    ]


def companion_problems(
    hints: list[str],
    target_text: str,
    cues: Sequence[Cue],
    text: str,
    language: LearningLanguage,
) -> list[str]:
    problems = []
    companions = _companions(hints, target_text, language)
    glosses = [gloss for cue in cues for gloss in GLOSS.findall(cue.situation) if words(gloss)]
    seen: dict[str, int] = {}
    for index, own in enumerate(companions):
        phrase = words(" ".join(own))
        for gloss in glosses:
            if len(phrase) > 1 and (
                contains_words(gloss, phrase) or contains_words(" ".join(phrase), words(gloss))
            ):
                problems.append(
                    f"recall_hints.{index}: “{' '.join(own)}” repeats a cue gloss; "
                    "use a collocate, situation or sentence frame instead",
                )
        for word in sorted(_content(own, language)):
            if word in seen:
                problems.append(
                    f"recall_hints.{index}: it shares “{word}” with recall_hints.{seen[word]}; "
                    "give each hint different companion words",
                )
            seen.setdefault(word, index)
    used = [found for own in companions if (found := _content(own, language))]
    source = set(words(text))
    if len(hints) > 1 and len(used) == len(hints) and all(found <= source for found in used):
        problems.append(
            "recall_hints: every companion comes from the example sentence; "
            "take at least one from a different context",
        )
    return problems


def gloss_frame_problems(cues: Sequence[Cue]) -> list[str]:
    problems = []
    for index, cue in enumerate(cues):
        tail = cue.situation.split(GAP_TEXT, 1)[-1] if GAP_TEXT in cue.situation else ""
        after = words(GLOSS.sub(" ", tail))
        for gloss in GLOSS.findall(cue.situation):
            last = words(gloss)[-1:] if words(gloss) else []
            if last and after and last[0] in FINAL_PREPOSITIONS and after[0] in PREPOSITIONS:
                problems.append(
                    f"cues.{index}: the gloss ends with “{last[0]}” before “{after[0]}” in the "
                    "cue; make it fit the sentence frame",
                )
    return problems


def repeated_gloss_problems(cues: Sequence[Cue]) -> list[str]:
    problems = []
    seen: dict[tuple[str, ...], int] = {}
    for index, cue in enumerate(cues):
        for gloss in GLOSS.findall(cue.situation):
            key = tuple(words(gloss))
            if key in seen:
                problems.append(
                    f"cues.{index}: it repeats the gloss of cues.{seen[key]}; "
                    "word each cue's gloss for its own context",
                )
            elif key:
                seen[key] = index
    return problems
