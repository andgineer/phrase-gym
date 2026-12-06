import asyncio
import itertools
import json
import threading
import time
from pathlib import Path

import pytest

from phrase_gym.coach.agents import antigravity
from phrase_gym.coach.agents.ai_agent import _run_agent_cli
from phrase_gym.coach.agents.antigravity import paced
from phrase_gym.coach.agents.antigravity_errors import agy_failure
from phrase_gym.coach.agents.command_template import quoted_command
from phrase_gym.coach.agents.subprocess import SubprocessResult
from phrase_gym.coach.cli_steps import CliError
from phrase_gym.coach.gemini_cli import GeminiCli, answer_object
from tests.executables import python_program
from tests.fake_agy import acp_log, fake_agy


@pytest.fixture(autouse=True)
def fresh_run(monkeypatch: pytest.MonkeyPatch) -> None:
    # Model switches and launch pacing last for one Coach process.
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    monkeypatch.setattr(antigravity, "_last_launch", [float("-inf")])


def test_gemini_runs_news_recaps_antigravity_command_on_the_low_model_without_overage(
    tmp_path: Path,
) -> None:
    gemini = GeminiCli(fake_agy(tmp_path), launch_delay=0)
    answer = asyncio.run(gemini.ask(tmp_path / "a", "recognize", "x", {"type": "object"}))
    assert answer == {"model": "gemini-4-hydrogen-low"}
    [[_, _, *arguments]] = [
        line.split() for line in (tmp_path / "asked.txt").read_text(encoding="utf-8").splitlines()
    ]
    log = tmp_path.resolve() / "a" / "recognize-stderr.log"
    assert arguments == [
        "--log-file",
        log.as_posix(),
        "--model",
        "gemini-4-hydrogen-low",
        "--dangerously-skip-permissions",
        "--output-format",
        "json",
        "--settings",
        '{"useG1Credits":false}',
        "-p",
    ]
    assert (
        (tmp_path / "a" / "recognize-stdout.log")
        .read_text(encoding="utf-8")
        .startswith("Here it is: {")
    )
    assert acp_log(tmp_path) == []


def run_paced(count: int, launch_seconds: float, delay: float) -> tuple[list[float], int]:
    starts: list[float] = []
    running = [0]
    most_running = [0]
    guard = threading.Lock()

    def launch() -> None:
        with guard:
            starts.append(time.monotonic())
            running[0] += 1
            most_running[0] = max(most_running[0], running[0])
        time.sleep(launch_seconds)
        with guard:
            running[0] -= 1

    stop = threading.Event()
    threads = [threading.Thread(target=paced, args=(launch, delay, stop)) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return starts, most_running[0]


def test_launches_longer_than_the_spacing_still_run_one_at_a_time() -> None:
    starts, most_running = run_paced(3, launch_seconds=0.3, delay=0.1)
    assert (len(starts), most_running) == (3, 1)


def test_short_launches_start_spaced_apart() -> None:
    starts, most_running = run_paced(3, launch_seconds=0.02, delay=0.3)
    assert (len(starts), most_running) == (3, 1)
    assert all(later - earlier >= 0.3 for earlier, later in itertools.pairwise(starts))


def result_with(tmp_path: Path, exit_code: int, stderr: str, stdout: str = "") -> SubprocessResult:
    (tmp_path / "out.log").write_text(stdout, encoding="utf-8")
    (tmp_path / "err.log").write_text(stderr, encoding="utf-8")
    return SubprocessResult(exit_code, False, tmp_path / "out.log", tmp_path / "err.log")


@pytest.mark.parametrize(
    ("stderr", "reason"),
    [
        ("You are not logged into Antigravity.", "Gemini: Not logged into Antigravity"),
        ("Individual quota reached. Resets in 103h45m22s", "Gemini: Antigravity weekly quota"),
        (
            "RetryableQuotaError: You have exhausted your capacity on this model.",
            "Gemini: Antigravity API quota exhausted (rate limit)",
        ),
        ("fatal: something else", "Gemini: agent exit code 1"),
    ],
)
def test_antigravity_failures_are_classified_like_news_recap(
    tmp_path: Path, stderr: str, reason: str
) -> None:
    failure = agy_failure(result_with(tmp_path, 1, stderr), "Gemini")
    assert failure is not None and failure.startswith(reason)


def test_the_startup_login_line_is_ignored_once_agy_authenticates(tmp_path: Path) -> None:
    log = "You are not logged into Antigravity\nsilent auth succeeded\nfatal: oops"
    assert agy_failure(result_with(tmp_path, 1, log), "Gemini") == "Gemini: agent exit code 1"
    assert agy_failure(result_with(tmp_path, 0, log, "{}"), "Gemini") is None


@pytest.mark.parametrize(
    "response",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'Answer: {"a": 1} Done.'],
)
def test_the_answer_object_is_read_from_the_response_text(response: str) -> None:
    assert answer_object(response, "recognize") == {"a": 1}


def test_a_response_without_an_object_is_malformed() -> None:
    with pytest.raises(CliError, match="Gemini returned no JSON object during recognize"):
        answer_object("I could not decide.", "recognize")


def test_the_runner_redirects_agys_log_into_the_stderr_file(tmp_path: Path) -> None:
    script = python_program(tmp_path / "agy", "import json, sys\nprint(json.dumps(sys.argv[1:]))\n")
    (tmp_path / "p.md").write_text("x", encoding="utf-8")
    started = time.monotonic()
    result = _run_agent_cli(
        prompt_file=tmp_path / "p.md",
        stdout_path=tmp_path / "out.log",
        stderr_path=tmp_path / "err.log",
        timeout_seconds=10,
        command_template=f"{script} {{model}} -p x",
        values={"model": "--model m"},
    )
    assert time.monotonic() - started < 10
    arguments = json.loads(result.stdout_path.read_text(encoding="utf-8"))
    assert arguments[:2] == ["--log-file", (tmp_path / "err.log").as_posix()]


def test_a_windows_agy_exe_is_recognized_by_its_name(tmp_path: Path) -> None:
    script = python_program(
        tmp_path / "agy.exe", "import json, sys\nprint(json.dumps(sys.argv[1:]))\n"
    )
    (tmp_path / "p.md").write_text("x", encoding="utf-8")
    result = _run_agent_cli(
        prompt_file=tmp_path / "p.md",
        stdout_path=tmp_path / "out.log",
        stderr_path=tmp_path / "err.log",
        timeout_seconds=10,
        command_template=f"{quoted_command(str(script))} {{model}} -p x",
        values={"model": "--model m"},
    )
    assert json.loads(result.stdout_path.read_text(encoding="utf-8"))[0] == "--log-file"
