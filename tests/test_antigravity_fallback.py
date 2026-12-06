import asyncio
import json
from pathlib import Path

import pytest

from phrase_gym.coach.agents import antigravity
from phrase_gym.coach.agents.antigravity import _agy_fallback_models
from phrase_gym.coach.agents.antigravity_discovery import AntigravityCatalog, discover_models
from phrase_gym.coach.cli_steps import CliError
from phrase_gym.coach.gemini_cli import GeminiCli
from tests.executables import python_program
from tests.fake_agy import acp_log, asked, fake_agy, session

NEW_FAMILY = ("gemini-9-new-family-high", "gemini-9-new-family-low")


@pytest.fixture(autouse=True)
def fresh_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    monkeypatch.setattr(antigravity, "_last_launch", [float("-inf")])


def gemini(agy: str, tmp_path: Path, model: str = "--model gemini-4-hydrogen-low") -> GeminiCli:
    return GeminiCli(agy, model=model, launch_delay=0, saved_model=tmp_path / "saved.json")


def ask(cli: GeminiCli, attempt: Path) -> dict:
    return asyncio.run(cli.ask(attempt, "recognize", "x", {}))


def test_a_retired_model_is_replaced_by_the_accounts_current_family_at_the_same_effort(
    tmp_path: Path,
) -> None:
    bin_dir = tmp_path / "bin"
    agy = fake_agy(bin_dir, accepted=NEW_FAMILY, catalog=session(NEW_FAMILY))
    cli = gemini(agy, tmp_path)
    assert ask(cli, tmp_path / "a") == ask(cli, tmp_path / "b") == {"model": NEW_FAMILY[1]}
    assert asked(bin_dir) == ["gemini-4-hydrogen-low", NEW_FAMILY[1], NEW_FAMILY[1]]
    assert antigravity.agy_model_in_use(cli.model) == f"--model {NEW_FAMILY[1]}"
    assert json.loads((tmp_path / "saved.json").read_text(encoding="utf-8")) == {
        "rejected": "--model gemini-4-hydrogen-low",
        "replacement": f"--model {NEW_FAMILY[1]}",
    }


def test_the_next_coach_run_starts_on_the_saved_replacement_without_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "bin"
    agy = fake_agy(bin_dir, accepted=NEW_FAMILY, catalog=session(NEW_FAMILY))
    ask(gemini(agy, tmp_path), tmp_path / "a")
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    discoveries = len(acp_log(bin_dir))
    assert ask(gemini(agy, tmp_path), tmp_path / "b") == {"model": NEW_FAMILY[1]}
    assert asked(bin_dir)[1:] == [NEW_FAMILY[1], NEW_FAMILY[1]]
    assert len(acp_log(bin_dir)) == discoveries


def test_a_saved_replacement_is_ignored_once_the_package_configures_another_model(
    tmp_path: Path,
) -> None:
    (tmp_path / "saved.json").write_text(
        json.dumps({"rejected": "--model gemini-3.8-flash-low", "replacement": "--model old"}),
        encoding="utf-8",
    )
    bin_dir = tmp_path / "bin"
    assert ask(gemini(fake_agy(bin_dir), tmp_path), tmp_path / "a") == {
        "model": "gemini-4-hydrogen-low"
    }
    assert asked(bin_dir) == ["gemini-4-hydrogen-low"]


def test_a_rejected_saved_replacement_is_rediscovered(tmp_path: Path) -> None:
    (tmp_path / "saved.json").write_text(
        json.dumps(
            {"rejected": "--model gemini-4-hydrogen-low", "replacement": f"--model {NEW_FAMILY[1]}"}
        ),
        encoding="utf-8",
    )
    bin_dir = tmp_path / "bin"
    newer = ("gemini-10-next-low",)
    agy = fake_agy(bin_dir, accepted=newer, catalog=session(newer))
    assert ask(gemini(agy, tmp_path), tmp_path / "a") == {"model": newer[0]}
    assert asked(bin_dir) == [NEW_FAMILY[1], newer[0]]
    assert (
        json.loads((tmp_path / "saved.json").read_text(encoding="utf-8"))["replacement"]
        == f"--model {newer[0]}"
    )


def test_the_requested_effort_is_kept(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    family = ("gemini-9-x-low", "gemini-9-x-medium", "gemini-9-x-high")
    agy = fake_agy(bin_dir, accepted=family, catalog=session(family))
    cli = gemini(agy, tmp_path, model="--model gemini-4-hydrogen-medium")
    assert ask(cli, tmp_path / "a") == {"model": "gemini-9-x-medium"}


@pytest.mark.parametrize(
    ("catalog", "closes"),
    [
        (session(NEW_FAMILY, tier="g1-pro-tier"), False),
        (session(("gemini-9-new-family-high", "claude-opus-5-5-low")), False),
        (None, True),
    ],
    ids=["paid tier", "no Gemini at that effort", "no metadata"],
)
def test_without_a_verified_free_gemini_the_rejection_stands(
    tmp_path: Path, catalog: dict | None, closes: bool
) -> None:
    bin_dir = tmp_path / "bin"
    agy = fake_agy(
        bin_dir,
        accepted=(*NEW_FAMILY, "claude-opus-5-5-low"),
        catalog=catalog,
        closes_discovery=closes,
    )
    with pytest.raises(CliError, match="Gemini: Invalid model/effort selection"):
        ask(gemini(agy, tmp_path), tmp_path / "a")
    assert asked(bin_dir) == ["gemini-4-hydrogen-low"]
    assert not (tmp_path / "saved.json").exists()


def test_at_most_three_replacements_are_tried_and_none_is_saved(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    family = tuple(f"gemini-{n}-x-low" for n in range(5, 10))
    agy = fake_agy(bin_dir, accepted=(), catalog=session(family))
    with pytest.raises(CliError, match="Invalid model/effort selection"):
        ask(gemini(agy, tmp_path), tmp_path / "a")
    assert asked(bin_dir) == ["gemini-4-hydrogen-low", *family[:3]]
    assert not (tmp_path / "saved.json").exists()


def test_a_quota_error_on_a_replacement_stops_the_search(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    family = ("gemini-5-x-low", "gemini-6-x-low")
    agy = fake_agy(bin_dir, accepted=family, catalog=session(family), quota=(family[0],))
    with pytest.raises(CliError, match="Antigravity"):
        ask(gemini(agy, tmp_path), tmp_path / "a")
    assert asked(bin_dir) == ["gemini-4-hydrogen-low", family[0]]
    assert not (tmp_path / "saved.json").exists()


def test_candidates_put_the_configured_family_then_the_cli_selection_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalog = AntigravityCatalog(
        "free-tier",
        "gemini-9-b-high",
        ("gemini-9-a-low", "gemini-9-b-high", "gemini-9-b-low", "gemini-4-x-low", "gpt-oss-low"),
    )
    monkeypatch.setattr(antigravity, "discover_models", lambda agy: catalog)
    assert _agy_fallback_models("--model gemini-4-x-low --foo", "agy") == [
        "--model gemini-4-x-low --foo",
        "--model gemini-9-b-low --foo",
        "--model gemini-9-a-low --foo",
    ]


def test_discovery_reads_the_catalog_without_a_prompt_or_api_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    google_keys = {"ANTIGRAVITY_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"}
    for key in google_keys:
        monkeypatch.setenv(key, "must-not-reach-discovery")
    agy = fake_agy(tmp_path, catalog=session(NEW_FAMILY, current=NEW_FAMILY[1]))
    assert discover_models(agy) == AntigravityCatalog("free-tier", NEW_FAMILY[1], NEW_FAMILY)
    environment, *messages = acp_log(tmp_path)
    assert not google_keys & set(environment["keys"])
    requests = [message for message in messages if "method" in message]
    assert [request["method"] for request in requests] == ["initialize", "session/new"]
    assert requests[0]["params"]["clientCapabilities"] == {}
    assert requests[1]["params"]["mcpServers"] == []
    [refusal] = [message for message in messages if "error" in message]
    assert refusal["id"] == 99


def test_discovery_gives_up_when_agy_is_missing_or_silent(tmp_path: Path) -> None:
    assert discover_models(str(tmp_path / "missing-agy")) is None
    silent = python_program(tmp_path / "silent" / "agy", "import time\ntime.sleep(30)\n")
    assert discover_models(str(silent), timeout=0.5) is None
