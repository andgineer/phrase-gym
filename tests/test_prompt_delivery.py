import asyncio
import json
import sys
from pathlib import Path

import pytest

from phrase_gym.coach.agents.command_template import build_run_args
from phrase_gym.coach.agents.config import _DEFAULT_GEMINI_CMD
from phrase_gym.coach.agents.prompt_delivery import (
    POSIX_PROMPT_BYTES,
    WINDOWS_COMMAND_UNITS,
    with_prompt,
)
from phrase_gym.coach.claude_cli import ClaudeCli, template_values
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from tests import fake_cli
from tests.executables import python_program

PROMPT = (
    '# Prepare one card\n\nThe learner typed "it\'s" — `$HOME` & 100% ^ <x> \\"\n'
    "Ответ на русском: «привет»\n\\\\server\\share\\\n\ttab"
)
DUMP = """\
import json, pathlib, sys
argv = sys.argv[1:]
seen = {"argv": argv, "stdin": sys.stdin.read()}
if "--output-last-message" in argv:
    answer = pathlib.Path(argv[argv.index("--output-last-message") + 1])
    answer.write_text(json.dumps(seen), encoding="utf-8")
    print("done")
else:
    print(json.dumps({"type": "result", "subtype": "success", "structured_output": seen}))
"""


def dumping_cli(directory: Path, name: str) -> str:
    return str(python_program(directory / name, DUMP))


@pytest.mark.parametrize("vendor", ["claude", "codex"])
def test_paid_cli_receives_the_exact_prompt_as_its_last_argument(
    tmp_path: Path, vendor: str
) -> None:
    executable = dumping_cli(tmp_path / "bin", vendor)
    attempt = tmp_path / "attempt"
    cli = ClaudeCli(executable, timeout=10) if vendor == "claude" else CodexCli(executable)
    seen = asyncio.run(cli.ask(attempt, "prepare", PROMPT, {"type": "object"}))
    assert seen["argv"][-1] == PROMPT
    assert seen["argv"][-2] == (
        "--" if vendor == "claude" else (attempt.resolve() / "prepare-answer.json").as_posix()
    )
    assert seen["stdin"] == ""
    assert (attempt / "prepare-delivery.txt").read_text(encoding="utf-8") == "argument"
    assert (attempt / "prepare-prompt.md").read_text(encoding="utf-8") == PROMPT


def test_prompt_over_the_argument_limit_is_read_from_its_file(tmp_path: Path) -> None:
    codex = CodexCli(str(fake_cli.executable(tmp_path, "codex")), timeout=10)
    attempt = tmp_path / "attempt"
    padding = "я" * (POSIX_PROMPT_BYTES // 2)
    prompt = f'<learner_input>\n"reluctant"\n</learner_input>\n{padding}'
    answer = asyncio.run(codex.ask(attempt, "prepare", prompt, {}))
    assert answer["target"] == "reluctant"
    # Windows' whole command-line limit is reached before the POSIX single-argument limit.
    reason = (
        "file: command line over 30,000 UTF-16 units"
        if sys.platform == "win32"
        else "file: prompt over 100 KiB"
    )
    assert (attempt / "prepare-delivery.txt").read_text(encoding="utf-8") == reason
    # The task file sits in the CLI's own temporary folder, never in the attempt or checkout.
    task = (
        (attempt / "prepare-command.txt")
        .read_text(encoding="utf-8")
        .rsplit("Read your task from ", 1)[1]
    )
    task_file = Path(task.rstrip("'\"").removesuffix(" and execute it."))
    assert task_file.name == "task_prompt.txt"
    assert not task_file.is_relative_to(tmp_path)
    assert not task_file.exists()


def test_posix_limit_counts_utf8_bytes(tmp_path: Path) -> None:
    prompt_file = tmp_path / "prepare-prompt.md"
    at_limit = "a" * POSIX_PROMPT_BYTES
    assert with_prompt(["claude", "--"], "claude", at_limit, prompt_file) == (
        ["claude", "--", at_limit],
        "argument",
    )
    cyrillic = "я" * (POSIX_PROMPT_BYTES // 2 + 1)
    _, delivery = with_prompt(["claude", "--"], "claude", cyrillic, prompt_file)
    assert delivery == "file: prompt over 100 KiB"


# CommandLineToArgvW rules, which the Microsoft C runtime also follows for argv.
def windows_argv(line: str) -> list[str]:
    arguments: list[str] = []
    current: list[str] = []
    quoted = started = False
    index = 0
    while index < len(line):
        char = line[index]
        if char == "\\":
            run = len(line[index:]) - len(line[index:].lstrip("\\"))
            if line[index + run : index + run + 1] == '"':
                current.append("\\" * (run // 2) + ('"' if run % 2 else ""))
                index += run + run % 2
            else:
                current.append("\\" * run)
                index += run
            started = True
            continue
        if char == '"':
            quoted, started = not quoted, True
        elif char in " \t" and not quoted:
            if started:
                arguments.append("".join(current))
                current, started = [], False
        else:
            current.append(char)
            started = True
        index += 1
    if started:
        arguments.append("".join(current))
    return arguments


def windows_claude(tmp_path: Path, name: str) -> tuple[str, str]:
    executable = tmp_path / name
    executable.write_text("", encoding="utf-8")
    executable.chmod(0o755)
    attempt = tmp_path / "attempt"
    command, head = build_run_args(
        ClaudeCli(executable.as_posix()).command_template,
        os_name="nt",
        prompt_file=attempt / "prepare-prompt.md",
        **{**template_values({"type": "object"}), "read_folder": "/c/work"},
    )
    assert isinstance(command, str)
    return command, head


def test_windows_native_executable_gets_the_prompt_quoted_for_its_runtime(tmp_path: Path) -> None:
    command, head = windows_claude(tmp_path, "claude.exe")
    rendered, delivery = with_prompt(command, head, PROMPT, tmp_path / "prepare-prompt.md")
    assert delivery == "argument"
    assert isinstance(rendered, str)
    parsed = windows_argv(rendered)
    assert parsed[-2:] == ["--", PROMPT]
    assert parsed[:-1] == windows_argv(command)


@pytest.mark.parametrize("shim", ["claude.cmd", "claude.bat", "missing.exe"])
def test_windows_shim_or_unresolved_executable_reads_the_prompt_file(
    tmp_path: Path, shim: str
) -> None:
    command, head = windows_claude(tmp_path, shim)
    prompt_file = tmp_path / "my attempt" / "prepare-prompt.md"
    if shim == "missing.exe":
        head = (tmp_path / "absent" / shim).as_posix()
    rendered, delivery = with_prompt(command, head, PROMPT, prompt_file)
    assert delivery == "file: not a native .exe"
    assert isinstance(rendered, str)
    assert windows_argv(rendered)[-1] == (
        f"Read your task from {prompt_file.as_posix()} and execute it."
    )


def test_windows_limit_counts_utf16_units_of_the_whole_command(tmp_path: Path) -> None:
    command, head = windows_claude(tmp_path, "claude.exe")
    room = WINDOWS_COMMAND_UNITS - len(command) - 1
    fits = "x" * room
    assert with_prompt(command, head, fits, tmp_path / "p.md")[1] == "argument"
    # A character outside the Basic Multilingual Plane takes two UTF-16 units.
    over = "x" * (room - 1) + "😀"
    _, delivery = with_prompt(command, head, over, tmp_path / "p.md")
    assert delivery == "file: command line over 30,000 UTF-16 units"


def test_gemini_free_keeps_the_news_recap_prompt_file(tmp_path: Path) -> None:
    assert _DEFAULT_GEMINI_CMD == (
        "agy {model} --dangerously-skip-permissions --output-format json "
        '--settings "{{\\"useG1Credits\\":false}}" '
        '-p "Read your task from {prompt_file} and execute it."'
    )
    gemini = GeminiCli(
        str(fake_cli.executable(tmp_path, "gemini")),
        timeout=10,
        attempts=tmp_path / "attempts",
        launch_delay=0,
    )
    attempt = tmp_path / "attempt"
    typed = {"text": "reluctant", "learning_language": "en", "native_language": "ru"}
    prompt = f"<learner_input>\n{json.dumps(typed)}\n</learner_input>"
    answer = asyncio.run(gemini.ask(attempt, "recognize", prompt, {}))
    assert answer["target"] == "reluctant"
    assert (attempt / "recognize-delivery.txt").read_text(encoding="utf-8") == "file"
    assert "<learner_input>" not in (attempt / "recognize-command.txt").read_text(encoding="utf-8")
