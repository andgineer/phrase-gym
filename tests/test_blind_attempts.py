import asyncio
from pathlib import Path
from typing import Any

import pytest

from phrase_gym.coach.blind_attempts import NO_FRONTS, BlindReader
from phrase_gym.coach.card_fronts import card_fronts
from phrase_gym.coach.preparation import prepare_card
from phrase_gym.coach.preparation_cli import PreparationError
from phrase_gym.coach.prompt_text import language_values
from phrase_gym.contracts.coach_contracts import CoachWork
from phrase_gym.contracts.sentence_contracts import ImportSentence

WORK = CoachWork(
    package_id="coach-1",
    text="on the fence — my own words",
    learning_language="en",
    native_language="ru",
    translation=False,
)
PICTURE = "sitting between two gardens"


def sentence(text: str, hint: str = "o… t… f…") -> dict[str, Any]:
    return {
        "text": text,
        "hidden": [{"text": "on the fence", "occurrence": None}],
        "meaning": "undecided",
        "situation": None,
        "partner_line": None,
        "hints": [hint],
        "easier": [{"hidden": [{"text": "fence", "occurrence": None}], "hints": [PICTURE]}],
    }


def card(*sentences: dict[str, Any]) -> dict[str, Any]:
    return {
        "outcome": "ready",
        "reason": "",
        "target": "on the fence",
        "correction": None,
        "card": {
            "explanation": "**on the fence** means undecided, a secret of this card.",
            "sentences": list(sentences),
            "usage_contexts": ["decisions"],
            "detailed_explanation": None,
        },
    }


MOVING = "I'm still on the fence about moving."
JOB = "She's on the fence about the job."


class ScriptedCli:
    """Answers each step from a script and keeps every prompt it was given."""

    def __init__(self, answers: dict[str, Any]):
        self.answers = answers
        self.prompts: dict[str, str] = {}

    async def ask(self, _: Path, step: str, prompt: str, __: dict[str, Any]) -> dict[str, Any]:
        self.prompts[step] = prompt
        answer = self.answers[step]
        if isinstance(answer, Exception):
            raise answer
        return answer


def attempts(*answers: tuple[str, list[str]]) -> dict[str, Any]:
    return {
        "attempts": [
            {"puzzle": number, "answer": answer, "others": others}
            for number, (answer, others) in enumerate(answers, 1)
        ]
    }


def test_the_reader_never_sees_the_card_and_the_review_sees_every_answer(tmp_path: Path) -> None:
    finding = {"field": "sentences.1.hints.0", "problem": "p", "correction": "c"}
    cli = ScriptedCli(
        {
            "prepare": card(sentence(MOVING), sentence(JOB)),
            "attempt": attempts(("On the fence!", []), ("of two minds", ["on the fence"])),
            "attempt-easier": attempts(("fence", ["wall"]), ("fence", [])),
            "review": {"findings": [finding]},
            "revise": card(sentence(MOVING), sentence(JOB, "o… t… f… · 3 words")),
            "attempt-2": attempts(("on the fence", [])),
            "review-2": {"findings": []},
        }
    )
    asyncio.run(prepare_card(WORK, cli, tmp_path))
    for step in ("attempt", "attempt-easier", "attempt-2"):
        prompt = cli.prompts[step]
        assert all(known not in prompt for known in ("on the fence", "my own words", "secret"))
        assert "English at B2+ level" in prompt and "{{" not in prompt
    # Full recall is answered without the easier fronts, which show half of it.
    assert "on the __________" not in cli.prompts["attempt"]
    review = cli.prompts["review"]
    assert "Expected: on the fence\nReader: On the fence! (as expected)" in review
    assert "Reader: of two minds (DIFFERENT)\nReader's other answers: on the fence" in review
    assert "Reader: fence (as expected)\nReader's other answers: wall" in review
    # Only the corrected front is read again; the others keep their answers.
    assert "Puzzle 1\nLine: She's" in cli.prompts["attempt-2"]
    assert MOVING.split(" on ")[0] not in cli.prompts["attempt-2"]
    assert "Reader: of two minds" not in cli.prompts["review-2"]
    assert "Reader's other answers: wall" in cli.prompts["review-2"]


@pytest.mark.parametrize("failing", ["attempt", "attempt-easier"])
def test_a_failed_reading_fails_the_card_like_any_other_step(tmp_path: Path, failing: str) -> None:
    answers = {
        "prepare": card(sentence(MOVING)),
        "attempt": attempts(("on the fence", [])),
        "attempt-easier": attempts(("fence", [])),
    }
    cli = ScriptedCli(answers | {failing: PreparationError("usage limit")})
    with pytest.raises(PreparationError, match="usage limit"):
        asyncio.run(prepare_card(WORK, cli, tmp_path))
    assert "review" not in cli.prompts
    cli = ScriptedCli(answers | {failing: {"attempts": None}})
    with pytest.raises(PreparationError, match="returned no attempts"):
        asyncio.run(prepare_card(WORK, cli, tmp_path))


def test_an_unanswered_or_missing_front_is_told_to_the_reviewer(tmp_path: Path) -> None:
    fronts = card_fronts({0: ImportSentence.model_validate({"sentence_id": "s", **sentence(JOB)})})
    cli = ScriptedCli({"attempt": attempts(), "attempt-easier": attempts(("fence", []))})
    reader = BlindReader(cli, tmp_path, language_values(WORK))
    assert "Expected: on the fence\nReader: no answer" in asyncio.run(reader.tried("", fronts))
    assert asyncio.run(BlindReader(cli, tmp_path, {}).tried("", [])) == NO_FRONTS
