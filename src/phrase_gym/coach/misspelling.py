import re

from phrase_gym.coach.check_words import FUNCTION_WORDS, LOOKALIKE_WORDS
from phrase_gym.coach.hint_checks import contains_words, words
from phrase_gym.contracts.languages import LearningLanguage

QUOTED = re.compile(
    r"«([^»]*)»|“([^”]*)”|„([^“”]*)[“”]|‚([^‘’]*)[‘’]|‘([^’]*)’|‹([^›]*)›|\"([^\"]*)\""
    r"|(?<![\w'])'([^'\n]+?)'(?![\w'])|\*\*(.+?)\*\*|(?<!\*)\*([^*\n]+)\*(?!\*)",
)


def typed_form(original: str, corrected: str) -> re.Pattern[str]:
    # A capitalisation-only fix such as "das auto" -> "das Auto" must still allow the fixed form.
    flags = 0 if original.casefold() == corrected.casefold() else re.IGNORECASE
    return re.compile(rf"(?<![\w']){re.escape(original.strip())}(?![\w'])", flags)


def is_real_word(original: str, language: LearningLanguage) -> bool:
    folded = original.strip().casefold()
    return (
        len(folded.split()) == 1 and folded in FUNCTION_WORDS[language] | LOOKALIKE_WORDS[language]
    )


def _typed_pairs(original: str, typed: str) -> list[list[str]]:
    """The typo with each word beside it in the learner's input, such as "your right"."""
    found, typo = words(typed), words(original)
    return [
        found[index : index + 2]
        for at, word in enumerate(found)
        if [word] == typo
        for index in (at - 1, at)
        if index >= 0 and index + 2 <= len(found)
    ]


def mentions_typo(
    text: str,
    original: str,
    corrected: str,
    language: LearningLanguage,
    typed: str = "",
) -> bool:
    """Whether a card text shows the learner's typo, beyond correct uses of the same real word."""
    typo = typed_form(original, corrected)
    if not is_real_word(original, language):
        return bool(typo.search(text))
    quoted = (
        next(part for part in match.groups() if part is not None) for match in QUOTED.finditer(text)
    )
    # A real word is wrong only where the learner used it, so its typed neighbours give it away.
    return any(typo.fullmatch(part.strip()) for part in quoted) or any(
        contains_words(text, pair) for pair in _typed_pairs(original, typed)
    )
