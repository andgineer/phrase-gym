from collections.abc import Sequence

from phrase_gym.contracts.sentence_contracts import HiddenPart, ImportSentence, spans_of
from phrase_gym.contracts.sentence_gaps import masked


def _front(
    place: str,
    sentence: ImportSentence,
    hidden: Sequence[HiddenPart],
    hint: str,
) -> str:
    rows = [("Other speaker", sentence.partner_line), ("Situation", sentence.situation)]
    rows += [("Meaning", sentence.meaning), ("Hint", hint)]
    shown = "\n".join(f"{label}: {text}" for label, text in rows if text)
    return f"[{place}]\n{masked(sentence.text, spans_of(sentence.text, hidden))}\n{shown}"


def card_fronts(sentences: dict[int, ImportSentence]) -> str:
    """Every puzzle with each of its hints as the learner sees it, without its answer."""
    fronts = []
    for index, sentence in sentences.items():
        place = f"sentences.{index}"
        puzzles = [(place, sentence.hidden, sentence.hints)]
        puzzles += [
            (f"{place}.easier.{number}", puzzle.hidden, puzzle.hints)
            for number, puzzle in enumerate(sentence.easier)
        ]
        fronts += [
            _front(f"{name}.hints.{at}", sentence, hidden, hint)
            for name, hidden, hints in puzzles
            for at, hint in enumerate(hints)
        ]
    return "\n\n".join(fronts) or "None: the automatic checks refuse every sentence as it stands."
