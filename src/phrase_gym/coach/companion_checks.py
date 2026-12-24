from phrase_gym.coach.check_words import MINOR_WORDS
from phrase_gym.coach.hint_checks import contains_words, letters, parse_hint, words
from phrase_gym.contracts.import_contracts import ImportPhrase, ImportSentence, spans_of
from phrase_gym.contracts.languages import LearningLanguage

# Words that are also verb particles ("carry on", "get on", "take over") are left out, because a
# phrasal-verb meaning may legitimately end on one before a prepositional continuation.
FINAL_PREPOSITIONS = frozenset(["about", "of", "for", "to", "with", "at", "by", "from", "into"])
PREPOSITIONS = FINAL_PREPOSITIONS | {"on", "in", "over"}


def _content(companions: list[str], language: LearningLanguage) -> set[str]:
    minor = MINOR_WORDS[language]
    return {word for word in words(" ".join(companions)) if word.strip("'") not in minor}


def companion_problems(
    place: str,
    sentence: ImportSentence,
    target_text: str,
    language: LearningLanguage,
) -> list[str]:
    problems = []
    target = [letters(word) for word in words(target_text) if letters(word)]
    seen: dict[str, int] = {}
    for index, hint in enumerate(sentence.hints):
        own = sum(parse_hint(f"{place}.hints.{index}", hint, target, language).companions, [])
        phrase = words(" ".join(own))
        meaning = words(sentence.meaning)
        if len(phrase) > 1 and (
            contains_words(sentence.meaning, phrase)
            or (meaning and contains_words(" ".join(phrase), meaning))
        ):
            problems.append(
                f"{place}.hints.{index}: “{' '.join(own)}” repeats the meaning; "
                "use a collocate, situation or sentence frame instead",
            )
        for word in sorted(_content(own, language)):
            if word in seen:
                problems.append(
                    f"{place}.hints.{index}: it shares “{word}” with {place}.hints.{seen[word]}; "
                    "give each hint different companion words",
                )
            seen.setdefault(word, index)
    return problems


def meaning_problems(place: str, sentence: ImportSentence, target_text: str) -> list[str]:
    problems = []
    target = words(target_text)
    if target and contains_words(sentence.meaning, target):
        problems.append(
            f"{place}.meaning: it contains the answer “{target_text}”; paraphrase it instead",
        )
    last_hidden = spans_of(sentence.text, sentence.hidden)[-1]
    after = words(sentence.text[last_hidden[1] :])
    last = words(sentence.meaning)[-1:]
    if last and after and last[0] in FINAL_PREPOSITIONS and after[0] in PREPOSITIONS:
        problems.append(
            f"{place}.meaning: it ends with “{last[0]}” before “{after[0]}” in the sentence; "
            "make it fit the sentence frame",
        )
    return problems


def repeated_meaning_problems(phrase: ImportPhrase) -> list[str]:
    problems = []
    seen: dict[tuple[str, ...], int] = {}
    for index, sentence in enumerate(phrase.sentences):
        key = tuple(words(sentence.meaning))
        if key in seen:
            problems.append(
                f"sentences.{index}.meaning: it repeats the meaning of sentences.{seen[key]}; "
                "word each one for its own sentence",
            )
        elif key:
            seen[key] = index
    return problems
