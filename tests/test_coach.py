import asyncio
import json
import re
import time
from dataclasses import replace
from pathlib import Path, PureWindowsPath

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach import paths, voice_file
from phrase_gym.coach.agents.ai_agent import _inject_skip_git_flag
from phrase_gym.coach.agents.command_template import build_run_args
from phrase_gym.coach.agents.config import CLAUDE_MODEL, CODEX_MODEL
from phrase_gym.coach.claude_cli import ClaudeCli, claude_command, rule_path, template_values
from phrase_gym.coach.cli_steps import CliError, attempts_root
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.piper_speech import PiperSpeech
from phrase_gym.coach.preparation import CardPreparer
from phrase_gym.coach.server_api import CoachApi
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.worker import process_once
from tests import fake_cli
from tests.coach_client import ClientCoachApi
from tests.coach_environment import assert_only_the_login_is_used, set_learner_environment
from tests.executables import process_running
from tests.phrase_packages import request_status, submit_coach


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:8000", "http://localhost:8941/"],
)
def test_coach_accepts_only_canonical_loopback_authority(url: str) -> None:
    assert CoachApi(url).base_url == url.rstrip("/")


@pytest.mark.parametrize(
    "url",
    ["https://server.example.ts.net", "https://server.example.ts.net:8443/"],
)
def test_coach_accepts_the_private_tailscale_address(url: str) -> None:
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
        "http://server.example.ts.net:8443",
        "https://server.example.ts.net:8443/other",
        "https://server.example.ts.net.attacker.example",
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
    package_id = submit_coach(client, text).json()["request_id"]
    preparer = CardPreparer(cli, cli.attempts)
    assert process_once(
        ClientCoachApi(client), preparer, SpeechRouter(speech or PiperSpeech(None, fake=True))
    )
    return request_status(client, package_id)


def attempts(cli: Cli) -> list[Path]:
    return sorted(cli.attempts.iterdir()) if cli.attempts.exists() else []


def coach_phrases(client: TestClient) -> list[dict[str, object]]:
    lessons = client.get("/api/lessons?language=en").json()["items"]
    coach = [lesson["id"] for lesson in lessons if lesson["title"] == "Coach practice"]
    if not coach:
        return []
    return client.get("/api/phrases", params={"language": "en", "lesson_id": coach[0]}).json()[
        "items"
    ]


def stored(client: TestClient, text: str) -> dict[str, list[str]]:
    with client.app.state.database.read() as connection:
        rows = connection.execute(
            "SELECT text, hints_json FROM sentences WHERE phrase_id="
            "(SELECT phrase_id FROM sentences WHERE text=?) ORDER BY position",
            (text,),
        ).fetchall()
    return {
        "texts": [row["text"] for row in rows],
        "hints": [hint for row in rows for hint in json.loads(row["hints_json"])],
    }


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
    assert stored(client, "She felt reluctant today.")["texts"] == [
        "She felt reluctant today.",
        "They like reluctant here.",
        "You know reluctant too.",
    ]
    for item in coach_phrases(client):
        sentences = client.get(f"/api/phrases/{item['id']}").json()["sentences"]
        audio = [client.get(entry["reference_url"]) for entry in sentences]
        assert all(response.content.startswith(b"RIFF") for response in audio)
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
        (
            "stubborn",
            "The prepared card failed its checks: sentences.0: Value error, hints cannot repeat",
        ),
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
    claimed, printed = capsys.readouterr().out.split("\n", 1)
    assert claimed == f"Coach is preparing “{text}” (en)."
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
    assert capsys.readouterr().out == (
        "Coach is preparing “by and large” (en).\n"
        f"Coach could not prepare “by and large”: {reason}\n"
    )
    assert run_coach_once(client, cli, "by and large")["status"] == "added"
    claimed, published = capsys.readouterr().out.splitlines()
    assert claimed == "Coach is preparing “by and large” (en)."
    assert re.fullmatch(r"Coach published “by and large” after \d+ s\.", published)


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


def test_every_cli_keeps_the_learners_environment_without_keys_billing_or_session(
    tmp_path: Path, cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_learner_environment(monkeypatch)
    answer = asyncio.run(cli.ask(tmp_path / "env", "probe", "ECHO-ENVIRONMENT", {}))
    assert_only_the_login_is_used(set(answer["environment"]))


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
    values = template_values({"type": "object"}, os_name="posix")
    read_folder = values.pop("read_folder")
    assert callable(read_folder)
    arguments, head = build_run_args(
        claude_command("claude", temp_root, home),
        prompt_file=temp_root / "work" / "input" / "task_prompt.txt",
        read_folder=read_folder(temp_root / "work"),
        os_name="posix",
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


def test_attempts_live_in_the_per_user_coach_folder_unless_overridden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PHRASE_GYM_COACH_WORKSPACE", raising=False)
    assert attempts_root() == paths.coach_cache_dir() / "attempts"
    assert voice_file.voice_dir().parent == paths.coach_models_dir()
    assert not attempts_root().is_relative_to(Path(__file__).resolve().parents[1])
    assert CodexCli().attempts == ClaudeCli().attempts == GeminiCli().attempts == attempts_root()
    monkeypatch.setenv("PHRASE_GYM_COACH_WORKSPACE", str(tmp_path / "chosen"))
    assert attempts_root() == tmp_path / "chosen" / "attempts"


def test_codex_skips_project_instructions_and_unused_tool_features_on_its_pinned_model(
    tmp_path: Path,
) -> None:
    attempt = tmp_path / "attempt"
    codex = CodexCli()
    arguments, _ = build_run_args(
        codex.command_template,
        os_name="posix",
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
        (attempt / "review-schema.json").as_posix(),
        "--output-last-message",
        (attempt / "review-answer.json").as_posix(),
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
            if stderr.exists() and stderr.read_text(encoding="utf-8").strip():
                break
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    started = time.monotonic()
    asyncio.run(cancel_while_running())
    # Without the stop event, shutdown waits for the step timeout (10 s) instead.
    assert time.monotonic() - started < 5
    pid = int((attempt / "prepare-stderr.log").read_text(encoding="utf-8").split()[0])
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and process_running(pid):
        time.sleep(0.1)
    assert not process_running(pid)
