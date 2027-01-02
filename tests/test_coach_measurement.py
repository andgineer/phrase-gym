import asyncio
import json
from pathlib import Path

import pytest

from phrase_gym.coach.agents import antigravity
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.contracts.coach_contracts import CoachWork
from scripts import measure_coach, report_coach
from tests import fake_cli


@pytest.fixture
def inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Two invented inputs, so that no test depends on the real sets."""
    path = tmp_path / "inputs.json"
    chosen = {"language": "en", "translation": False, "inputs": ["clean", "insufficient"]}
    path.write_text(json.dumps({"tiny": chosen}), encoding="utf-8")
    monkeypatch.setattr(measure_coach, "INPUT_SETS", path)
    return path


def measured(cli, folder: Path, route: str) -> bool:
    return asyncio.run(measure_coach.run(folder, "tiny", route, cli))


def results(folder: Path, route: str) -> dict[str, dict]:
    paths = sorted((folder / f"tiny-{route}").glob("*/result.json"))
    return {path.parent.name: json.loads(path.read_text("utf-8")) for path in paths}


def claude(tmp_path: Path, failure: str = "") -> ClaudeCli:
    folder = tmp_path / (failure or "working")
    folder.mkdir()
    fake = fake_cli.executable(folder, "claude", failure=failure, attempts_under=tmp_path)
    return ClaudeCli(str(fake), timeout=10)


def test_every_committed_input_is_work_coach_accepts() -> None:
    sets = json.loads(measure_coach.INPUT_SETS.read_text(encoding="utf-8"))
    assert {chosen["language"] for chosen in sets.values()} == {"en", "de", "sr"}
    for chosen in sets.values():
        assert len(set(chosen["inputs"])) == len(chosen["inputs"]) > 0
        for text in chosen["inputs"]:
            CoachWork(
                package_id="input",
                text=text,
                learning_language=chosen["language"],
                native_language="ru",
                translation=chosen["translation"],
            )


@pytest.mark.parametrize("route", ["claude", "codex", "gemini-free"])
def test_a_run_keeps_the_answers_of_successful_cards(
    tmp_path: Path, inputs: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    vendor = route.removesuffix("-free")
    fake = str(fake_cli.executable(tmp_path, vendor))
    cli = {
        "claude": lambda: ClaudeCli(fake, timeout=10),
        "codex": lambda: measure_coach.CodexWithUsage(fake, timeout=10),
        "gemini-free": lambda: GeminiCli(
            fake, timeout=10, launch_delay=0, saved_model=tmp_path / "model.json"
        ),
    }[route]()
    run = tmp_path / "run"
    assert measured(cli, run, route)
    first = results(run, route)["01-try1"]
    assert first["outcome"] == ("basic card" if route == "gemini-free" else "card")
    step = "recognize" if route == "gemini-free" else "prepare"
    assert step in [made["step"] for made in first["steps"]]
    assert (run / f"tiny-{route}" / "01-try1" / f"{step}-answer.json").is_file()


def test_codex_is_asked_for_token_counts_and_nothing_else_changes() -> None:
    plain = measure_coach.CodexCli().command_template
    counted = measure_coach.CodexWithUsage().command_template
    assert " --json " in counted
    assert counted.replace("--json ", "") == plain


def test_a_service_failure_stops_the_run_and_the_next_one_continues(
    tmp_path: Path, inputs: Path
) -> None:
    run = tmp_path / "run"
    assert not measured(claude(tmp_path, "usage-limit"), run, "claude")
    assert list(results(run, "claude")) == ["01-try1"]
    assert measured(claude(tmp_path), run, "claude")
    outcomes = {name: result["outcome"] for name, result in results(run, "claude").items()}
    assert outcomes == {"01-try1": "service failure", "01-try2": "card", "02-try1": "refused"}


def test_an_unusable_answer_is_a_result_and_not_a_service_failure(
    tmp_path: Path, inputs: Path
) -> None:
    chosen = {"language": "en", "translation": False, "inputs": ["malformed"]}
    inputs.write_text(json.dumps({"tiny": chosen}), encoding="utf-8")
    assert measured(claude(tmp_path), tmp_path / "run", "claude")
    assert results(tmp_path / "run", "claude")["01-try1"]["outcome"] == "invalid answer"


def test_tokens_are_read_from_both_paid_transcripts(tmp_path: Path) -> None:
    log = tmp_path / "prepare-stdout.log"
    usage = {"input_tokens": 3, "cache_read_input_tokens": 20, "cache_creation_input_tokens": 7}
    log.write_text(json.dumps({"usage": usage | {"output_tokens": 5}}), encoding="utf-8")
    assert report_coach.tokens(log) == {
        "uncached input": 3,
        "cache read": 20,
        "cache write": 7,
        "output": 5,
    }
    usage = {"input_tokens": 30, "cached_input_tokens": 20, "output_tokens": 5}
    turn = json.dumps({"type": "turn.completed", "usage": usage})
    log.write_text(f"starting\n{turn}\n{turn}\n", encoding="utf-8")
    assert report_coach.tokens(log) == {"uncached input": 20, "cache read": 40, "output": 10}


def test_the_report_counts_every_try_and_hides_the_route_from_the_reviewer(
    tmp_path: Path, inputs: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = tmp_path / "run"
    measured(claude(tmp_path, "usage-limit"), run, "claude")
    measured(claude(tmp_path), run, "claude")
    review = tmp_path / "review"
    capsys.readouterr()
    report_coach.main([str(run), "--blind", str(review)])
    shown = capsys.readouterr().out
    assert "Inputs: 2 (1 card, 1 refused)" in shown
    # One failed call, four for the card and one refusal.
    assert "Calls: 6," in shown
    key = json.loads((review / "blind-key.json").read_text(encoding="utf-8"))
    assert sorted(key.values()) == ["run/tiny-claude/01-try2", "run/tiny-claude/02-try1"]
    cards = {path.stem: path.read_text(encoding="utf-8") for path in (review / "blind").iterdir()}
    assert cards.keys() == key.keys()
    assert not any("claude" in text.lower() or "try" in text for text in cards.values())
    card = next(text for name, text in cards.items() if key[name].endswith("01-try2"))
    assert card.index("## Fronts") < card.index("## Answers") < card.index("## Complete result")
    with pytest.raises(FileExistsError):
        report_coach.main([str(run), "--blind", str(review)])
