from phrase_gym.coach.hint_checks import HintAnswer, contains_words, parse_hint, words
from phrase_gym.contracts.connecting_words import CONNECTING_WORDS
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_contracts import ImportSentence


def _content(companions: list[str], language: LearningLanguage) -> set[str]:
    minor = CONNECTING_WORDS.get(language, frozenset())
    return {word for word in words(" ".join(companions)) if word.strip("'") not in minor}


def companion_problems(
    place: str,
    meaning_text: str,
    hints: list[str],
    answer: HintAnswer,
) -> list[str]:
    problems = []
    seen: dict[str, int] = {}
    for index, hint in enumerate(hints):
        own = sum(parse_hint(f"{place}.hints.{index}", hint, answer).companions, [])
        phrase = words(" ".join(own))
        meaning = words(meaning_text)
        # “not to” repeats nothing of “choose not to”; its content word says what it is about.
        if (
            len(phrase) > 1
            and _content(own, answer.language)
            and (
                contains_words(meaning_text, phrase)
                or (meaning and contains_words(" ".join(phrase), meaning))
            )
        ):
            problems.append(
                f"{place}.hints.{index}: “{' '.join(own)}” repeats the meaning; "
                "use a collocate, situation or sentence frame instead",
            )
        for word in sorted(_content(own, answer.language)):
            if word in seen:
                problems.append(
                    f"{place}.hints.{index}: it shares “{word}” with {place}.hints.{seen[word]}; "
                    "give each hint different companion words",
                )
            seen.setdefault(word, index)
    return problems


def meaning_problems(place: str, sentence: ImportSentence, target_text: str) -> list[str]:
    target = words(target_text)
    if target and contains_words(sentence.meaning, target):
        return [f"{place}.meaning: it contains the answer “{target_text}”; paraphrase it instead"]
    return []
