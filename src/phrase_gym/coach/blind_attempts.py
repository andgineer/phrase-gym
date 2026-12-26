import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from phrase_gym.coach.card_fronts import Front
from phrase_gym.coach.preparation_cli import Cli, PreparationError
from phrase_gym.coach.prompt_text import render, schema

NO_FRONTS = "None: the automatic checks refuse every sentence as it stands."


def _attempts(answer: dict[str, Any], fronts: Sequence[Front]) -> dict[str, dict[str, Any]]:
    given = answer.get("attempts")
    if not isinstance(given, list):
        raise PreparationError("The preparation CLI returned no attempts at the puzzles")
    numbered = {entry.get("puzzle"): entry for entry in given if isinstance(entry, dict)}
    return {
        front.shown: numbered[number]
        for number, front in enumerate(fronts, 1)
        if isinstance(numbered.get(number, {}).get("answer"), str)
    }


def _reported(front: Front, attempt: dict[str, Any] | None) -> str:
    lines = [f"[{front.place}]", front.shown, f"Expected: {front.answer}"]
    if attempt is None:
        lines.append("Reader: no answer")
    else:
        same = "as expected" if front.accepts(attempt["answer"]) else "DIFFERENT"
        lines.append(f"Reader: {attempt['answer']} ({same})")
        others = [other for other in attempt.get("others") or [] if isinstance(other, str)]
        if others:
            lines.append(f"Reader's other answers: {' | '.join(others)}")
    return "\n".join(lines)


class BlindReader:
    """Answers the fronts of a card in sessions that see neither the target nor the card."""

    def __init__(self, cli: Cli, attempt: Path, values: dict[str, str]):
        self.cli = cli
        self.attempt = attempt
        self.values = values
        self.known: dict[str, dict[str, Any]] = {}

    async def _ask(self, step: str, fronts: Sequence[Front]) -> None:
        if not fronts:
            return
        shown = "\n\n".join(
            f"Puzzle {number}\n{front.shown}" for number, front in enumerate(fronts, 1)
        )
        prompt = render("attempt.md", **self.values, fronts=shown)
        answer = await self.cli.ask(self.attempt, step, prompt, schema("attempt.schema.json"))
        self.known |= _attempts(answer, fronts)

    async def tried(self, number: str, fronts: Sequence[Front]) -> str:
        """Every front with the reader's answers; a front that did not change is not read again."""
        new = [front for front in fronts if front.shown not in self.known]
        # An easier front shows part of the full answer, so another session reads those.
        results = await asyncio.gather(
            self._ask(f"attempt{number}", [front for front in new if not front.easier]),
            self._ask(f"attempt-easier{number}", [front for front in new if front.easier]),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result
        reports = [_reported(front, self.known.get(front.shown)) for front in fronts]
        return "\n\n".join(reports) or NO_FRONTS
