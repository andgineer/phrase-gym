import asyncio
import json
import os
import time
from dataclasses import replace
from pathlib import Path, PureWindowsPath

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach import cli_steps, paths, voice_file
from phrase_gym.coach.agents.ai_agent import _inject_skip_git_flag
from phrase_gym.coach.agents.command_template import build_run_args
from phrase_gym.coach.agents.config import _DEFAULT_AGENT_API_KEY_VARS, CLAUDE_MODEL, CODEX_MODEL
from phrase_gym.coach.claude_cli import ClaudeCli, claude_command, rule_path, template_values
from phrase_gym.coach.cli_steps import CliError, attempts_root
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.preparation import CardPreparer
from phrase_gym.coach.speech import PiperSpeech
from phrase_gym.coach.worker import CoachApi, process_once
from tests import fake_cli
from tests.coach_client import ClientCoachApi


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:8000", "http://localhost:8941/"],
)
def test_coach_accepts_only_canonical_loopback_authority(url: str) -> None:
    assert CoachApi(url).base_url == url.rstrip("/")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000@attacker.example",
        "http://user@localhost:8000",
        "https://localhost:8000",
        "http://attacker.example:8000",
        "http://localhost",
        "http://localhost:0",
        "http://localhost:99999",
        "http://localhost:8000/other",
        "http://localhost:8000?next=attacker.example",
    ],
)
def test_coach_rejects_non_loopback_or_ambiguous_url(url: str) -> None:
    with pytest.raises(ValueError, match="loopback"):
        CoachApi(url)


Cli = ClaudeCli | CodexCli | GeminiCli
LABEL = {ClaudeCli: "Claude", CodexCli: "Codex", GeminiCli: "Gemini"}


def fake_cli_for(vendor: str, tmp_path: Path) -> Cli:
    fake = str(fake_cli.executable(tmp_path, vendor))
    if vendor == "claude":
        return ClaudeCli(fake, timeout=10, attempts=tmp_path / "attempts")
    if vendor == "gemini":
        return GeminiCli(fake, timeout=10, attempts=tmp_path / "attempts", launch_delay=0)
    return CodexCli(fake, timeout=10, attempts=tmp_path / "attempts")


@pytest.fixture(params=["claude", "codex", "gemini"])
def cli(request: pytest.FixtureRequest, tmp_path: Path) -> Cli:
    return fake_cli_for(request.param, tmp_path)


# Gemini free recognizes input for basic practice; the subscriptions still author enriched cards.
@pytest.fixture(params=["claude", "codex"])
def enriched_cli(request: pytest.FixtureRequest, tmp_path: Path) -> Cli:
    return fake_cli_for(request.param, tmp_path)


def run_coach_once(
    client: TestClient,
    cli: Cli,
    text: str,
    speech: PiperSpeech | None = None,
) -> dict[str, object]:
    package_id = client.post(
        "/api/coach/requests", json={"text": text, "learning_language": "en"}
    ).json()["request_id"]
    preparer = CardPreparer(cli, cli.attempts)
    assert process_once(ClientCoachApi(client), preparer, speech or PiperSpeech(None, fake=True))
    return client.get(f"/api/imports/{package_id}").json()


def attempts(cli: Cli) -> list[Path]:
    return sorted(cli.attempts.iterdir()) if cli.attempts.exists() else []


def coach_phrases(client: TestClient) -> list[dict[str, object]]:
    lessons = client.get("/api/lessons?language=en").json()["items"]
    coach = [lesson["id"] for lesson in lessons if lesson["title"] == "Added with Coach"]
    if not coach:
        return []
    return client.get("/api/phrases", params={"language": "en", "lesson_id": coach[0]}).json()[
        "items"
    ]


def stored(client: TestClient, text: str) -> dict[str, object]:
    with client.app.state.database.read() as connection:
        row = connection.execute(
            "SELECT cues_json, hints_json FROM phrases WHERE text=?", (text,)
        ).fetchone()
    return {"cues": json.loads(row["cues_json"]), "hints": json.loads(row["hints_json"])}


def test_typed_phrase_and_word_are_prepared_reviewed_and_published(
    client: TestClient, enriched_cli: Cli
) -> None:
    cli = enriched_cli
    phrase = run_coach_once(client, cli, "strongly believe — We strongly believe it works.")
    word = run_coach_once(client, cli, "reluctant")
    assert (phrase["status"], phrase["added_count"]) == ("added", 1)
    assert (word["status"], word["added_count"]) == ("added", 1)
    texts = sorted(item["text"] for item in coach_phrases(client))
    assert texts == ["She felt reluctant today.", "We strongly believe it works."]
    assert len(stored(client, "She felt reluctant today.")["cues"]) == 3
    assert attempts(cli) == []


def test_review_findings_are_applied_before_publication(
    client: TestClient, enriched_cli: Cli
) -> None:
    cli = enriched_cli
    assert run_coach_once(client, cli, "leaky")["status"] == "added"
    assert "leaky" not in stored(client, "She felt leaky today.")["hints"]


LOGIN = "not logged in; log in to the CLI in a terminal, then submit the text again"
REASONS = {
    "Codex": {
        "malformed": "Codex returned malformed JSON during prepare",
        "usage-limit": "Codex: rate limit hit; submit the text again later (during prepare)",
        "subscription-limit": "Codex: usage limit reached; submit the text again after "
        "Nov 13th, 2026 4:58 PM (during prepare)",
        "logged-out": f"Codex: {LOGIN} (during prepare)",
    },
    "Claude": {
        "malformed": "Claude returned no structured answer during prepare",
        "usage-limit": "Claude: rate limit hit; submit the text again later (during prepare)",
        "subscription-limit": "Claude: usage limit reached; submit the text again after "
        "6pm (Europe/Belgrade) (during prepare)",
        "logged-out": f"Claude: {LOGIN} (during prepare)",
    },
}


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("insufficient zzz", "No English word or expression was found in the input."),
        ("malformed reply", "malformed"),
        ("usage-limit", "usage-limit"),
        ("subscription-limit", "subscription-limit"),
        ("stubborn", "The prepared card failed its checks: recall_hints.0: the hint gives"),
        ("logged-out", "logged-out"),
        (
            "unauthorized quota: usage limit reached, please run /login echo-transcript",
            "exited",
        ),
    ],
)
def test_failed_preparation_keeps_its_reason_and_publishes_nothing(
    client: TestClient,
    enriched_cli: Cli,
    capsys: pytest.CaptureFixture[str],
    text: str,
    reason: str,
) -> None:
    cli = enriched_cli
    label = LABEL[type(cli)]
    reason = REASONS[label].get(reason, reason)
    if reason == "exited":
        reason = f"{label}: agent exit code 1 (during prepare)"
    status = run_coach_once(client, cli, text)
    assert status["status"] == "error"
    assert str(status["error"]).startswith(reason)
    assert coach_phrases(client) == []
    [attempt] = attempts(cli)
    printed = capsys.readouterr().out
    assert printed.startswith(f"Coach could not prepare “{text}”: {reason}")
    assert f"(details: {attempt})" in printed
    notices = client.get("/api/practice/facts?language=en").json()["notices"]
    [outcome] = client.get("/api/coach/inbox").json()["items"]
    if text.startswith("insufficient"):
        assert notices == []
        assert outcome["outcome"] == "rejected"
    else:
        assert [(notice["label"], notice["kind"]) for notice in notices] == [(text, "coach")]
        assert outcome["outcome"] == "failed"


def test_piper_failure_after_preparation_is_reported(
    client: TestClient, enriched_cli: Cli, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = enriched_cli
    speech = PiperSpeech(None, fake=True, fake_failures=1)
    status = run_coach_once(client, cli, "by and large", speech)
    reason = "Synthetic preparation failure; correct the setup and retry"
    assert (status["status"], status["error"]) == ("error", reason)
    assert capsys.readouterr().out == f"Coach could not prepare “by and large”: {reason}\n"
    assert run_coach_once(client, cli, "by and large")["status"] == "added"


def test_missing_cli_and_timeout_fail_with_concrete_reasons(tmp_path: Path, cli: Cli) -> None:
    label = LABEL[type(cli)]
    missing = replace(cli, executable="definitely-not-an-installed-cli")
    with pytest.raises(CliError, match=f"{label}: Agent command not found"):
        asyncio.run(missing.ask(tmp_path / "a", "prepare", "x", {}))
    slow = replace(cli, timeout=1)
    prompt = '<learner_input>\n"slow"\n</learner_input>'
    with pytest.raises(CliError, match=f"{label}: agent timed out \\(during prepare\\)"):
        asyncio.run(slow.ask(tmp_path / "b", "prepare", prompt, {}))
    assert (tmp_path / "b" / "prepare-stderr.log").exists()


def test_child_keeps_the_learners_environment_without_its_api_keys(
    tmp_path: Path, cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    keys = _DEFAULT_AGENT_API_KEY_VARS[
        {ClaudeCli: "claude", CodexCli: "codex"}.get(type(cli), "gemini")
    ]
    for name in keys:
        monkeypatch.setenv(name, "secret")
    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    answer = asyncio.run(cli.ask(tmp_path / "env", "probe", "ECHO-ENVIRONMENT", {}))
    seen = set(answer["environment"])
    assert {"HOME", "PATH", "SYSTEMROOT"} <= seen
    assert not seen & set(keys)


CLAUDE_OPTIONS = [
    "-p",
    "--model",
    "claude-opus-5-5",
    "--effort",
    "medium",
    "--output-format",
    "json",
    "--json-schema",
    '{"type": "object"}',
    "--no-session-persistence",
    "--tools",
    "Read",
    "--allowed-tools",
]


def claude_arguments(temp_root: Path, home: Path) -> list[str]:
    values = template_values({"type": "object"})
    read_folder = values.pop("read_folder")
    assert callable(read_folder)
    arguments, head = build_run_args(
        claude_command("claude", temp_root, home),
        prompt_file=temp_root / "work" / "input" / "task_prompt.txt",
        read_folder=read_folder(temp_root / "work"),
        **values,
    )
    assert isinstance(arguments, list) and head == "claude"
    return arguments


def test_claude_reads_only_its_call_folder_and_never_the_home_folder_on_macos_and_linux() -> None:
    assert claude_arguments(Path("/private/var/folders/T"), Path("/Users/learner")) == [
        "claude",
        *CLAUDE_OPTIONS,
        "Read(//private/var/folders/T/work/**)",
        "--disallowed-tools",
        "Read(~/**)",
        "Read(//**/.env)",
        "Read(//**/.env.*)",
        "--permission-mode",
        "manual",
        "--permission-prompts",
        "none",
        "--strict-mcp-config",
        "--setting-sources",
        "user",
        # The runner appends the prompt after the end of options.
        "--",
    ]


def test_a_temporary_folder_inside_home_keeps_only_the_env_file_denies() -> None:
    home = Path("/home/learner")
    arguments = claude_arguments(home / "AppData" / "Local" / "Temp", home)
    denied = arguments[
        arguments.index("--disallowed-tools") + 1 : arguments.index("--permission-mode")
    ]
    assert denied == ["Read(//**/.env)", "Read(//**/.env.*)"]


def test_a_windows_folder_is_written_in_claudes_rule_form() -> None:
    folder = PureWindowsPath(r"C:\Users\learner\AppData\Local\Temp\tmp1")
    assert rule_path(folder) == "/c/Users/learner/AppData/Local/Temp/tmp1"
    assert f"Read(/{rule_path(folder)}/**)" == "Read(//c/Users/learner/AppData/Local/Temp/tmp1/**)"
    assert rule_path(Path("/tmp/tmp1")) == "/tmp/tmp1"


def test_attempts_stay_in_the_ignored_coach_folder_of_the_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checkout = Path(__file__).resolve().parents[1]
    monkeypatch.delenv("PHRASE_GYM_COACH_WORKSPACE", raising=False)
    assert attempts_root() == checkout / ".phrase-gym-coach" / "attempts"
    assert CodexCli().attempts == ClaudeCli().attempts == GeminiCli().attempts == attempts_root()
    monkeypatch.setenv("PHRASE_GYM_COACH_WORKSPACE", str(tmp_path / "chosen"))
    assert cli_steps.coach_workspace() == tmp_path / "chosen"
    monkeypatch.delenv("PHRASE_GYM_COACH_WORKSPACE")
    installed = tmp_path / "lib" / "site-packages" / "phrase_gym" / "coach" / "cli_steps.py"
    installed.parent.mkdir(parents=True)
    monkeypatch.setattr(cli_steps, "__file__", str(installed))
    assert cli_steps.coach_workspace() == paths.coach_cache_dir()
    assert voice_file.voice_cache_dir().parent == paths.coach_cache_dir()


def test_codex_skips_project_instructions_and_unused_tool_features_on_its_pinned_model(
    tmp_path: Path,
) -> None:
    attempt = tmp_path / "attempt"
    codex = CodexCli()
    arguments, _ = build_run_args(
        codex.command_template,
        prompt_file=attempt / "review-prompt.md",
        **codex.template_values(attempt, "review"),
    )
    assert isinstance(arguments, list)
    disabled = ["plugins", "apps", "image_generation", "goals", "tool_suggest"]
    assert _inject_skip_git_flag(arguments) == [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "--model",
        "gpt-6.1-sol",
        "-c",
        "model_reasoning_effort=medium",
        "--ephemeral",
        "--color",
        "never",
        "-c",
        "project_doc_max_bytes=0",
        *[part for name in disabled for part in ("-c", f"features.{name}=false")],
        "--output-schema",
        str(attempt / "review-schema.json"),
        "--output-last-message",
        str(attempt / "review-answer.json"),
    ]
    assert (CLAUDE_MODEL, CODEX_MODEL) == (
        "--model claude-opus-5-5 --effort medium",
        "--model gpt-6.1-sol -c model_reasoning_effort=medium",
    )


def test_each_cli_call_runs_in_a_fresh_empty_folder_outside_its_attempt(
    tmp_path: Path, cli: Cli
) -> None:
    attempt = tmp_path / "attempts" / "one"
    first = asyncio.run(cli.ask(attempt, "probe", "ECHO-CWD", {}))["cwd"]
    second = asyncio.run(cli.ask(attempt, "probe-2", "ECHO-CWD", {}))["cwd"]
    assert first != second
    for folder in map(Path, (first, second)):
        assert not folder.is_relative_to(tmp_path)
        assert not folder.is_relative_to(Path(__file__).resolve().parents[1])
        assert not folder.exists()
    assert (attempt / "probe-stdout.log").is_file()


def test_cancelling_a_step_stops_the_cli_child_promptly(tmp_path: Path, cli: Cli) -> None:
    attempt = tmp_path / "stop"
    prompt = '<learner_input>\n"slow"\n</learner_input>'

    async def cancel_while_running() -> None:
        task = asyncio.create_task(cli.ask(attempt, "prepare", prompt, {}))
        stderr = attempt / "prepare-stderr.log"
        for _ in range(100):
            await asyncio.sleep(0.1)
            if stderr.exists() and stderr.read_text().strip():
                break
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    started = time.monotonic()
    asyncio.run(cancel_while_running())
    # Without the stop event, shutdown waits for the step timeout (10 s) instead.
    assert time.monotonic() - started < 5
    pid = int((attempt / "prepare-stderr.log").read_text().split()[0])
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and process_exists(pid):
        time.sleep(0.1)
    assert not process_exists(pid)


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True
