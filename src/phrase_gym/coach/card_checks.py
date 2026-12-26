from contextlib import suppress
from typing import Any

from pydantic import ValidationError

from phrase_gym.coach.companion_checks import (
    companion_problems,
    meaning_problems,
)
from phrase_gym.coach.hint_checks import (
    HintAnswer,
    contains_words,
    hint_problems,
    misplaced_fragments,
    parse_hint,
    words,
)
from phrase_gym.coach.misspelling import mentions_typo
from phrase_gym.contracts.hint_words import letters
from phrase_gym.contracts.import_contracts import ImportPhrase
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.puzzle_rules import complete_words
from phrase_gym.contracts.sentence_contracts import ImportSentence, spans_of
from phrase_gym.contracts.sentence_gaps import Span, hidden_wording, masked

MAX_SENTENCES = 3


def _named_sentences(card: dict[str, Any]) -> list[Any]:
    return [
        {**sentence, "sentence_id": f"s{index}"} if isinstance(sentence, dict) else sentence
        for index, sentence in enumerate(card.get("sentences") or [], 1)
    ]


def phrase_of(answer: dict[str, Any], item_id: str) -> ImportPhrase:
    """The model's card with the identities that the program owns."""
    card = answer["card"]
    return ImportPhrase.model_validate(
        {
            **card,
            "sentences": _named_sentences(card),
            "target": answer.get("target"),
            "item_id": item_id,
        },
    )


def valid_sentences(answer: dict[str, Any]) -> dict[int, ImportSentence]:
    """The draft's sentences that make real cards, by their place in it."""
    found = {}
    for index, sentence in enumerate(_named_sentences(answer.get("card") or {})):
        with suppress(ValidationError):
            found[index] = ImportSentence.model_validate(sentence)
    return found


def _validation_problems(error: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in item['loc']) or 'card'}: {item['msg']}"
        for item in error.errors()
    ]


def _visible(sentence: ImportSentence, spans: list[Span]) -> str:
    shown = masked(sentence.text, spans)
    return " ".join([shown, sentence.situation or "", sentence.partner_line or ""])


def _gap_problems(
    place: str,
    sentence: ImportSentence,
    spans: list[Span],
    target: list[str],
) -> list[str]:
    if contains_words(_visible(sentence, spans), target):
        return [f"{place}: the visible text shows the complete target"]
    # Another form of the target, or one split by other words, is for the reviewer to judge.
    hidden = hidden_wording(sentence.text, spans)
    if contains_words(sentence.text, target) and words(hidden) != target:
        return [f"{place}.hidden: hide the whole target and nothing else"]
    return []


def _puzzle_problems(
    place: str,
    sentence: ImportSentence,
    puzzle: tuple[list[Span], list[str]],
    answer: HintAnswer,
) -> list[str]:
    """The hints of one puzzle, each judged with what that puzzle leaves visible."""
    spans, hints = puzzle
    visible = _visible(sentence, spans)
    spoken = complete_words(sentence.text, spans_of(sentence.text, sentence.hidden))
    missing = hidden_wording(sentence.text, spans)
    # Beside “auf______” a hint can also continue the visible letters, as “ste...” does.
    pieces = " ".join(piece for piece in words(missing) if piece not in words(answer.text))
    problems = []
    for index, hint in enumerate(hints):
        name = f"{place}.hints.{index}"
        if contains_words(hint, words(answer.text)):
            problems.append(f"{name}: the hint gives the complete target")
        problems += hint_problems(name, hint, answer, visible)
        problems += parse_hint(name, hint, HintAnswer(pieces, answer.language)).problems
        problems += misplaced_fragments(name, hint, f"{spoken} {missing}")
    return problems + companion_problems(place, sentence.meaning, hints, answer)


def _sentence_problems(
    place: str,
    sentence: ImportSentence,
    target_text: str,
    language: LearningLanguage,
) -> list[str]:
    full = spans_of(sentence.text, sentence.hidden)
    problems = [f"{place}: {problem}" for problem in sentence.front_problems(language)]
    problems += _gap_problems(place, sentence, full, words(target_text))
    given = sentence.given_verbs()
    target = HintAnswer(target_text, language, given)
    problems += _puzzle_problems(place, sentence, (full, sentence.hints), target)
    if not sentence.easier and len(letters(complete_words(sentence.text, full))) > 1:
        problems.append(f"{place}.easier: add a puzzle that shows part of the hidden wording")
    for index, puzzle in enumerate(sentence.easier):
        spans = spans_of(sentence.text, puzzle.hidden)
        answer = HintAnswer(complete_words(sentence.text, spans), language, given)
        name = f"{place}.easier.{index}"
        problems += _puzzle_problems(name, sentence, (spans, puzzle.hints), answer)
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
        for path, text in _shown({**answer["card"], "target": answer.get("target")}, "")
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
    if not words(str(answer.get("target") or "")):
        return ["target: missing"]
    problems = correction_problems(answer, typed)
    problems += misspelling_problems(answer, language, typed)
    # A sentence the import refuses must not hide what the others still need.
    for index, sentence in valid_sentences(answer).items():
        problems += _sentence_problems(
            f"sentences.{index}",
            sentence,
            str(answer["target"]),
            language,
        )
    try:
        phrase = phrase_of(answer, item_id)
    except ValidationError as error:
        return _validation_problems(error) + problems
    if len(phrase.sentences) > MAX_SENTENCES:
        problems.append(f"sentences: a card has at most {MAX_SENTENCES} sentences")
    return problems
