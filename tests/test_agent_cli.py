import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from phrase_gym.coach.agents.ai_agent import _inject_skip_git_flag, _run_agent_cli
from phrase_gym.coach.agents.cli_errors import _summarise_stderr, agent_failure
from phrase_gym.coach.agents.cli_errors import format_duration as _format_duration
from phrase_gym.coach.agents.cli_errors import parse_reset_in as _parse_reset_in
from phrase_gym.coach.agents.subprocess import SubprocessResult
from tests.coach_environment import assert_only_the_login_is_used, set_learner_environment

ERROR_LINE = re.compile(r"^ERROR:.*$", re.M)


def _fake_result(tmp_path: Path, **changes: object) -> SubprocessResult:
    fields = {
        "exit_code": 0,
        "timed_out": False,
        "stdout_path": tmp_path / "step-stdout.log",
        "stderr_path": tmp_path / "step-stderr.log",
    }
    return SubprocessResult(**{**fields, **changes})  # type: ignore[arg-type]


def _run_and_capture(tmp_path: Path, **kwargs) -> dict:
    captured: dict = {}
    (tmp_path / "step-prompt.md").write_text("the task", encoding="utf-8")

    def fake_run_subprocess(**kw):
        captured.update(kw)
        task = kw["cwd"] / "input" / "task_prompt.txt"
        captured["task"] = task.read_text(encoding="utf-8")
        return _fake_result(tmp_path)

    with patch("phrase_gym.coach.agents.ai_agent.run_subprocess", side_effect=fake_run_subprocess):
        _run_agent_cli(
            prompt_file=tmp_path / "step-prompt.md",
            stdout_path=tmp_path / "step-stdout.log",
            stderr_path=tmp_path / "step-stderr.log",
            timeout_seconds=10,
            command_template="echo {model} -- {prompt_file}",
            values={},
            **kwargs,
        )
    return captured


def _run_and_capture_env(tmp_path: Path, **kwargs) -> dict[str, str]:
    return _run_and_capture(tmp_path, **kwargs)["env"]


def test_the_learners_environment_reaches_the_agent_without_keys_billing_or_session(
    tmp_path, monkeypatch
):
    set_learner_environment(monkeypatch)
    assert_only_the_login_is_used(set(_run_and_capture_env(tmp_path)))


def test_the_cli_runs_in_a_fresh_folder_that_holds_its_task_and_is_removed_after(tmp_path):
    captured = _run_and_capture(tmp_path)
    folder = captured["cwd"]
    assert captured["task"] == "the task"
    assert not folder.is_relative_to(tmp_path)
    assert not folder.exists()
    command = (tmp_path / "step-command.txt").read_text(encoding="utf-8")
    # The empty model leaves a doubled space on Windows, where the command stays one string.
    assert command.split() == ["echo", "--", f"{folder.as_posix()}/input/task_prompt.txt"]


def test_inject_skip_git_list_with_exec() -> None:
    inp = ["codex", "exec", "--model", "o3"]
    out = _inject_skip_git_flag(inp)
    assert out == ["codex", "exec", "--skip-git-repo-check", "--model", "o3"]
    assert inp == ["codex", "exec", "--model", "o3"]


def test_inject_skip_git_list_no_exec() -> None:
    inp = ["codex", "--model", "o3"]
    out = _inject_skip_git_flag(inp)
    assert out == ["codex", "--skip-git-repo-check", "--model", "o3"]


def test_inject_skip_git_list_already_present() -> None:
    inp = ["codex", "exec", "--skip-git-repo-check", "--model", "o3"]
    out = _inject_skip_git_flag(inp)
    assert out == inp


def test_inject_skip_git_string() -> None:
    s = "codex exec --model o3"
    out = _inject_skip_git_flag(s)
    assert out == "codex exec --skip-git-repo-check --model o3"


def test_inject_skip_git_string_already_present() -> None:
    s = "codex exec --skip-git-repo-check --model o3"
    out = _inject_skip_git_flag(s)
    assert out == s


def test_summarise_ignores_429_inside_pids_and_trace_ids() -> None:
    text = "I0731 16:08:52.167611  4291 quota_manager.go:44] Trace: 0x429fe3d6590b3df6\n"
    assert _summarise_stderr(text) is None


def test_summarise_names_antigravity_capacity_and_rate_failures() -> None:
    busy = "ERROR: please try again in a minute. (UNAVAILABLE (code 503): No capacity available"
    assert _summarise_stderr(busy) == "service overloaded; submit the text again later"
    spent = "RetryableQuotaError: You have exhausted your capacity on this model."
    assert _summarise_stderr(spent) == "rate limit hit; submit the text again later"
    assert "not logged in" in (
        _summarise_stderr("ERROR: You are not logged into Antigravity.") or ""
    )


def test_summarise_detects_real_429_status() -> None:
    text = "request failed with status 429\n"
    assert _summarise_stderr(text) == "rate limit hit; submit the text again later"


def test_parse_reset_in_agy_format() -> None:
    assert _parse_reset_in("Resets in 103h45m22s.") == timedelta(hours=103, minutes=45, seconds=22)
    assert _parse_reset_in("Resets in 2d3h.") == timedelta(days=2, hours=3)
    assert _parse_reset_in("no reset here") is None


def test_format_duration() -> None:
    assert _format_duration(timedelta(hours=103, minutes=45)) == "4d 7h 45m"
    assert _format_duration(timedelta(minutes=45)) == "45m"
    assert _format_duration(timedelta(seconds=20)) == "less than a minute"


@pytest.mark.parametrize(
    ("text", "when"),
    [
        ("You've hit your 5-hour limit · resets 6pm (Europe/Belgrade)", "6pm (Europe/Belgrade)"),
        (
            "ERROR: You've hit your usage limit. Try again at Nov 13th, 2026 4:58 PM.",
            "Nov 13th, 2026 4:58 PM",
        ),
    ],
)
def test_summarise_usage_limit_names_the_stated_reset(text: str, when: str) -> None:
    assert _summarise_stderr(text) == f"usage limit reached; submit the text again after {when}"


def test_summarise_usage_limit_with_a_relative_reset() -> None:
    summary = _summarise_stderr("Individual quota reached. Resets in 3h20m.")
    assert summary is not None
    assert "(in 3h 20m)" in summary


def test_agent_failure_reads_only_the_cli_error_lines(tmp_path: Path) -> None:
    result = _fake_result(tmp_path, exit_code=1)
    result.stdout_path.write_text("", encoding="utf-8")
    result.stderr_path.write_text(
        "a quotation; not logged in? unauthorized\nnothing else\n", encoding="utf-8"
    )
    assert agent_failure(result, "Codex", ERROR_LINE) == "Codex: agent exit code 1"
    result.stderr_path.write_text("echo of prompt\nERROR: Not logged in\n", encoding="utf-8")
    assert agent_failure(result, "Codex", ERROR_LINE) == (
        "Codex: not logged in; log in to the CLI in a terminal, then submit the text again"
    )


def test_agent_failure_reports_timeout_and_empty_output(tmp_path: Path) -> None:
    timed_out = _fake_result(tmp_path, exit_code=124, timed_out=True)
    timed_out.stdout_path.write_text("", encoding="utf-8")
    timed_out.stderr_path.write_text("", encoding="utf-8")
    assert agent_failure(timed_out, "Claude", ERROR_LINE) == "Claude: agent timed out"
    empty = _fake_result(tmp_path)
    assert agent_failure(empty, "Claude", ERROR_LINE) == "Claude: no output produced"
    empty.stdout_path.write_text("{}", encoding="utf-8")
    assert agent_failure(empty, "Claude", ERROR_LINE) is None


def test_codex_given_as_a_full_path_still_skips_the_git_check(tmp_path):
    captured: list[list[str]] = []

    def fake_run_subprocess(**kw):
        captured.append(kw["run_args"])
        return _fake_result(tmp_path)

    with patch("phrase_gym.coach.agents.ai_agent.run_subprocess", side_effect=fake_run_subprocess):
        _run_agent_cli(
            prompt_file=tmp_path / "step-prompt.md",
            prompt="the task",
            stdout_path=tmp_path / "step-stdout.log",
            stderr_path=tmp_path / "step-stderr.log",
            timeout_seconds=10,
            command_template='/opt/homebrew/bin/codex exec {model} "{prompt_file}"',
            values={},
        )
    arguments = captured[0]
    if isinstance(arguments, str):
        assert arguments.startswith("/opt/homebrew/bin/codex exec --skip-git-repo-check ")
    else:
        assert arguments[:3] == ["/opt/homebrew/bin/codex", "exec", "--skip-git-repo-check"]


@pytest.mark.parametrize(
    "command",
    [r"C:\Tools\codex.exe exec --model m", r'"C:\Program Files\codex.exe" exec --model m'],
)
def test_a_windows_codex_path_still_gets_the_git_check_skipped(command: str) -> None:
    head, _, rest = command.rpartition(" exec ")
    assert _inject_skip_git_flag(command) == f"{head} exec --skip-git-repo-check {rest}"


def test_unrecognised_failures_keep_the_cli_error_text_but_not_the_prompt(tmp_path: Path) -> None:
    claude_errors = re.compile(r'^(?:Error|API Error)\b.*$|^.*"is_error":\s*true.*$', re.M)
    result = _fake_result(tmp_path, exit_code=1)
    result.stdout_path.write_text("", encoding="utf-8")
    result.stderr_path.write_text(
        "prompt echo: please quote\nAPI Error: 500 Internal server error\n", encoding="utf-8"
    )
    assert agent_failure(result, "Claude", claude_errors) == (
        "Claude: agent exit code 1: API Error: 500 Internal server error"
    )
    result.stderr_path.write_text("", encoding="utf-8")
    result.stdout_path.write_text(
        '{"type": "result", "is_error": true, "result": "Something unexpected broke"}\n',
        encoding="utf-8",
    )
    assert agent_failure(result, "Claude", claude_errors) == (
        "Claude: agent exit code 1: Something unexpected broke"
    )
