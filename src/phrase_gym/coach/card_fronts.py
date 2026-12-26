from dataclasses import dataclass

from phrase_gym.contracts.puzzle_rules import complete_words
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_contracts import ImportSentence
from phrase_gym.contracts.sentence_gaps import hidden_wording, masked


@dataclass(frozen=True, slots=True)
class Front:
    """One puzzle with one of its hints: what the learner sees, and the answer it waits for."""

    place: str
    easier: bool
    shown: str
    answer: str
    # The same answer when only the missing letters of a partial form are named.
    missing: str

    def accepts(self, attempt: str) -> bool:
        return search_key(attempt) in (search_key(self.answer), search_key(self.missing))


def _shown(sentence: ImportSentence, gapped: str, hint: str) -> str:
    rows = [("Other speaker", sentence.partner_line), ("Situation", sentence.situation)]
    rows += [("Line", gapped), ("Meaning", sentence.meaning), ("Hint", hint)]
    return "\n".join(f"{label}: {text}" for label, text in rows if text)


def card_fronts(sentences: dict[int, ImportSentence]) -> list[Front]:
    """Every puzzle with each of its hints."""
    return [
        Front(
            f"sentences.{index}{place}.hints.{at}",
            bool(place),
            _shown(sentence, masked(sentence.text, spans), hint),
            complete_words(sentence.text, spans),
            hidden_wording(sentence.text, spans),
        )
        for index, sentence in sentences.items()
        for place, spans, hints in sentence.puzzles()
        for at, hint in enumerate(hints)
    ]
