import re

from phrase_gym.coach.check_words import FUNCTION_WORDS, LOOKALIKE_WORDS
from phrase_gym.server.languages import LearningLanguage

QUOTED = re.compile(r"«([^»]*)»|“([^”]*)”|„([^“”]*)[“”]|\"([^\"]*)\"|\*\*(.+?)\*\*")


def typed_form(original: str, corrected: str) -> re.Pattern[str]:
    # A capitalisation-only fix such as "das auto" -> "das Auto" must still allow the fixed form.
    flags = 0 if original.casefold() == corrected.casefold() else re.IGNORECASE
    return re.compile(rf"(?<![\w']){re.escape(original.strip())}(?![\w'])", flags)


def is_real_word(original: str, language: LearningLanguage) -> bool:
    folded = original.strip().casefold()
    return (
        len(folded.split()) == 1 and folded in FUNCTION_WORDS[language] | LOOKALIKE_WORDS[language]
    )


def mentions_typo(text: str, original: str, corrected: str, language: LearningLanguage) -> bool:
    """Whether a card text shows the learner's typo, beyond correct uses of the same real word."""
    typed = typed_form(original, corrected)
    if not is_real_word(original, language):
        return bool(typed.search(text))
    quoted = (
        next(part for part in match.groups() if part is not None) for match in QUOTED.finditer(text)
    )
    return any(typed.fullmatch(part.strip()) for part in quoted)
