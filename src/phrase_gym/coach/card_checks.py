from typing import Any

from pydantic import ValidationError

from phrase_gym.coach.companion_checks import (
    companion_problems,
    meaning_problems,
    repeated_meaning_problems,
)
from phrase_gym.coach.hint_checks import contains_words, hint_problems, words
from phrase_gym.coach.misspelling import mentions_typo
from phrase_gym.contracts.import_contracts import ImportPhrase, ImportSentence, spans_of
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_gaps import hidden_wording, masked

SENTENCE_COUNTS = {"phrase": (1, 2), "word": (2, 3)}


def phrase_of(answer: dict[str, Any], item_id: str) -> ImportPhrase:
    """The model's card with the identities that the program owns."""
    card = answer["card"]
    sentences = [
        {**sentence, "sentence_id": f"s{index}"} if isinstance(sentence, dict) else sentence
        for index, sentence in enumerate(card.get("sentences") or [], 1)
    ]
    return ImportPhrase.model_validate(
        {**card, "sentences": sentences, "target": answer.get("target"), "item_id": item_id},
    )


def _validation_problems(error: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in item['loc']) or 'card'}: {item['msg']}"
        for item in error.errors()
    ]


def _visible(sentence: ImportSentence) -> str:
    shown = masked(sentence.text, spans_of(sentence.text, sentence.hidden))
    return " ".join([shown, sentence.situation or "", sentence.partner_line or ""])


def _gap_problems(place: str, sentence: ImportSentence, target: list[str]) -> list[str]:
    if contains_words(_visible(sentence), target):
        return [f"{place}: the visible text shows the complete target"]
    # Another form of the target, or one split by other words, is for the reviewer to judge.
    hidden = hidden_wording(sentence.text, spans_of(sentence.text, sentence.hidden))
    if contains_words(sentence.text, target) and words(hidden) != target:
        return [f"{place}.hidden: hide the whole target and nothing else"]
    return []


def _sentence_problems(
    place: str,
    sentence: ImportSentence,
    target_text: str,
    language: LearningLanguage,
) -> list[str]:
    target = words(target_text)
    problems = _gap_problems(place, sentence, target)
    for index, hint in enumerate(sentence.hints):
        name = f"{place}.hints.{index}"
        if contains_words(hint, target):
            problems.append(f"{name}: the hint gives the complete target")
        problems += hint_problems(name, hint, target_text, _visible(sentence), language)
    problems += companion_problems(place, sentence, target_text, language)
    return problems + meaning_problems(place, sentence, target_text)


def _whole_words(part: str, whole: str) -> bool:
    return part in whole and contains_words(whole, words(part))


def correction_problems(answer: dict[str, Any], typed: str) -> list[str]:
    correction = answer.get("correction")
    if correction is None:
        return []
    if not isinstance(correction, dict) or any(
        not isinstance(correction.get(key), str) or not correction[key].strip()
        for key in ("original", "corrected")
    ):
        return ["correction: give the original and corrected wording, or null"]
    original, corrected = correction["original"], correction["corrected"]
    target = str(answer.get("target") or "")
    checks = [
        (original == corrected, "correction: the corrected wording must differ from the original"),
        (
            not _whole_words(original, typed),
            "correction: the original must be whole words copied exactly from the input",
        ),
        (
            not _whole_words(corrected, target),
            "correction: the corrected wording must be the target or whole words of it",
        ),
    ]
    return [problem for failed, problem in checks if failed]


PROGRAM_IDENTITIES = {"item_id": True, "sentences": {"__all__": {"sentence_id"}}}


def _shown(value: object, path: str) -> list[tuple[str, str]]:
    if isinstance(value, str):
        return [(path, value)]
    if isinstance(value, dict):
        return [found for key, item in value.items() for found in _shown(item, f"{path}.{key}")]
    if isinstance(value, list):
        return [
            found for index, item in enumerate(value) for found in _shown(item, f"{path}.{index}")
        ]
    return []


def misspelling_problems(
    answer: dict[str, Any],
    phrase: ImportPhrase,
    language: LearningLanguage,
    typed: str,
) -> list[str]:
    correction = answer.get("correction")
    if not isinstance(correction, dict):
        return []
    original, corrected = correction.get("original"), correction.get("corrected")
    if not isinstance(original, str) or not isinstance(corrected, str) or not original.strip():
        return []
    return [
        f"{path.lstrip('.')}: do not mention the typed misspelling «{original}»; show only the "
        "corrected wording"
        for path, text in _shown(phrase.model_dump(exclude=PROGRAM_IDENTITIES), "")
        if mentions_typo(text, original, corrected, language, typed)
    ]


def card_problems(
    answer: dict[str, Any],
    item_id: str,
    typed: str,
    language: LearningLanguage,
) -> list[str]:
    """Structural checks; semantic quality stays with the reviewer."""
    card = answer.get("card")
    if not isinstance(card, dict):
        return ["card: missing"]
    kind = answer.get("kind")
    if kind not in SENTENCE_COUNTS:
        return ["kind: must be phrase or word"]
    if not words(str(answer.get("target") or "")):
        return ["target: missing"]
    try:
        phrase = phrase_of(answer, item_id)
    except ValidationError as error:
        return _validation_problems(error)
    problems = correction_problems(answer, typed)
    problems += misspelling_problems(answer, phrase, language, typed)
    low, high = SENTENCE_COUNTS[kind]
    if not low <= len(phrase.sentences) <= high:
        problems.append(f"sentences: a {kind} card needs {low} to {high} sentences")
    for index, sentence in enumerate(phrase.sentences):
        problems += _sentence_problems(f"sentences.{index}", sentence, phrase.target, language)
    return problems + repeated_meaning_problems(phrase)
