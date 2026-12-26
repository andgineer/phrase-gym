import asyncio
from pathlib import Path

import pytest

from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.preparation import prepare_card
from phrase_gym.coach.preparation_cli import PreparationError
from phrase_gym.contracts.coach_contracts import CoachWork
from tests import fake_cli

Cli = ClaudeCli | CodexCli


@pytest.fixture(params=["claude", "codex"])
def cli(request: pytest.FixtureRequest, tmp_path: Path) -> Cli:
    fake = str(fake_cli.executable(tmp_path, request.param))
    if request.param == "claude":
        return ClaudeCli(fake, timeout=10, attempts=tmp_path / "attempts")
    return CodexCli(fake, timeout=10, attempts=tmp_path / "attempts")


def typed(text: str) -> CoachWork:
    return CoachWork(
        package_id="coach-1",
        text=text,
        learning_language="en",
        native_language="ru",
        translation=False,
    )


FIRST_ROUND = ["prepare", "attempt", "attempt-easier", "review"]
# A front that the revision did not change is not read again.
SECOND_ROUND = [*FIRST_ROUND, "revise", "review-2"]


def calls(attempt: Path) -> list[str]:
    order = ["prepare", "attempt", "attempt-easier", "review", "revise"]
    order += ["attempt-2", "attempt-easier-2", "review-2", "revise-2", "repair"]
    made = {path.name.removesuffix("-prompt.md") for path in attempt.glob("*-prompt.md")}
    return [step for step in order if step in made]


@pytest.mark.parametrize(
    ("text", "steps"),
    [
        ("clean", FIRST_ROUND),
        ("leaky", [*FIRST_ROUND, "revise", "attempt-2", "attempt-easier-2", "review-2"]),
        ("picky", [*SECOND_ROUND, "revise-2"]),
        ("sticky", [*SECOND_ROUND, "revise-2"]),
        ("brittle", [*SECOND_ROUND, "revise-2", "repair"]),
    ],
    ids=[
        "clean first review",
        "clean second review",
        "two revisions",
        "first revision fails its checks",
        "last revision is repaired",
    ],
)
def test_a_corrected_card_is_reviewed_again_before_publication(
    cli: Cli, tmp_path: Path, text: str, steps: list[str]
) -> None:
    attempt = tmp_path / "attempt"
    prepared = asyncio.run(prepare_card(typed(text), cli, attempt))
    assert prepared.phrase.sentences[0].text == f"She felt {text} today."
    assert prepared.correction is None
    assert calls(attempt) == steps


def test_a_card_that_still_fails_after_its_repair_is_not_published(
    cli: Cli, tmp_path: Path
) -> None:
    attempt = tmp_path / "attempt"
    with pytest.raises(PreparationError, match="failed its checks: sentences.0: "):
        asyncio.run(prepare_card(typed("stubborn"), cli, attempt))
    assert calls(attempt)[-2:] == ["revise-2", "repair"]
    repair = (attempt / "repair-prompt.md").read_text(encoding="utf-8")
    assert "<review_findings>\n[]\n</review_findings>" in repair
    assert "hints cannot repeat the complete hidden wording" in repair


def test_the_second_review_judges_the_corrected_card_without_earlier_findings(
    cli: Cli, tmp_path: Path
) -> None:
    attempt = tmp_path / "attempt"
    asyncio.run(prepare_card(typed("leaky"), cli, attempt))
    second = (attempt / "review-2-prompt.md").read_text(encoding="utf-8")
    assert "The hint gives the whole target." not in second
    assert '"le... / one"' in second


def test_a_revision_that_finds_the_input_insufficient_ends_without_a_retry(
    cli: Cli, tmp_path: Path
) -> None:
    attempt = tmp_path / "attempt"
    with pytest.raises(PreparationError) as raised:
        asyncio.run(prepare_card(typed("giveup"), cli, attempt))
    assert raised.value.retry_helps is False
    assert str(raised.value) == "No English word or expression was found in the input."
    assert calls(attempt) == [*FIRST_ROUND, "revise"]
