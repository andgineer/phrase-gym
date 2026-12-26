from collections.abc import Sequence

from phrase_gym.contracts.connecting_words import carries_meaning
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.puzzle_rules import answer_words, complete_words
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_gaps import Span, masked


def _follows_in_order(parts: Sequence[str], shown: str) -> bool:
    position = 0
    for part in parts:
        found = shown.find(search_key(part), position)
        if found < 0:
            return False
        # The next part may start with the space that ends this one.
        position = found + len(search_key(part)) - 1
    return True


def _stretches(text: str, spans: Sequence[Span]) -> list[str]:
    """The hidden words, with those that only a space separates kept together."""
    joined: list[Span] = []
    for start, end in spans:
        if joined and not text[joined[-1][1] : start].strip():
            joined[-1] = (joined[-1][0], end)
        else:
            joined.append((start, end))
    return [complete_words(text, [span]) for span in joined]


def shown_answers(
    text: str,
    spans: Sequence[Span],
    beside: dict[str, str | None],
    language: LearningLanguage,
    *,
    full: bool,
) -> list[str]:
    """Nothing around the gaps shows what belongs in them."""
    words = answer_words(text, spans)
    stretches = _stretches(text, spans)
    leaks = [word.text for word in words if word.cut and carries_meaning(word.text, language)]
    # A lone connecting word gives nothing away, unless it is the very target of full recall.
    if len(stretches) == 1 and (len(words) > 1 or full or carries_meaning(stretches[0], language)):
        leaks.insert(0, stretches[0])
    apart = len(stretches) > 1
    in_order = apart and carries_meaning(" ".join(stretches), language)
    problems = []
    for place, value in {"sentence": masked(text, spans), **beside}.items():
        shown = search_key(value)
        found = next((leak for leak in leaks if search_key(leak) in shown), None)
        # A meaning with "either … or" answers that pair; a partner line can hold it by chance.
        paired = in_order or (apart and full and place == "meaning")
        if found is None and paired and _follows_in_order(stretches, shown):
            found = " … ".join(stretches)
        if found:
            problems.append(f"the visible {place} shows the hidden wording “{found}”")
    return problems
