from collections.abc import Collection, Sequence

from phrase_gym.contracts.connecting_words import carries_meaning
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.puzzle_rules import AnswerWord, answer_words, shown_letters
from phrase_gym.contracts.sentence_gaps import Span

Puzzle = tuple[Sequence[Span], Sequence[str]]

# "zuma____" beside "zum…" is no easier step. A hint of one letter cannot give fewer, as for "fair".
MIN_LETTERS_APART = 2


def _given(
    words: Sequence[AnswerWord],
    hint: str,
    bases: Collection[str],
    language: LearningLanguage,
) -> tuple[dict[int, str], int]:
    """The words that a hint writes whole, by their place, and how many letters stay hidden."""
    shown, _ = shown_letters(words, hint, bases)
    whole, left = {}, 0
    for word, places in zip(words, shown, strict=True):
        if places != word.hidden:
            left += len(word.hidden) - len(places)
        elif carries_meaning(word.text, language):
            whole[word.start] = word.text
        else:
            # The "for" of “a gift nobody thanks for” is part of the picture, not of the answer.
            left += len(word.hidden)
    return whole, left


def not_easier(
    text: str,
    full: Puzzle,
    easier: Puzzle,
    bases: Collection[str],
    language: LearningLanguage,
) -> list[str]:
    """An easier puzzle asks for less than full recall does once its hint is read."""
    full_words, easier_words = answer_words(text, full[0]), answer_words(text, easier[0])
    one_word_cut = len(full_words) == 1 and easier_words[0].cut
    problems = []
    for hint in full[1]:
        whole, left = _given(full_words, hint, bases, language)
        asked = next((word.text for word in easier_words if word.start in whole), None)
        if asked:
            problems.append(f"the full-recall hint “{hint}” already gives “{asked}”")
            continue
        given = sum(len(word.hidden) for word in full_words) - left
        apart = MIN_LETTERS_APART if one_word_cut and given > 1 else 0
        for other in easier[1]:
            fewer = left - _given(easier_words, other, bases, language)[1]
            if fewer < apart:
                compared = "more letters than" if fewer < 0 else "nearly as many letters as"
                problems.append(
                    f"with “{other}” it hides {compared} full recall with “{hint}”; "
                    "show more of the wording here or fewer letters there",
                )
    return problems
