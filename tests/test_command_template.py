from pathlib import Path

from phrase_gym.coach.agents.command_template import build_run_args as _build_run_args
from phrase_gym.coach.agents.command_template import one_argument, quoted_command


def test_build_run_args_windows_quotes_prompt_file_with_spaces() -> None:
    run_args, command_head = _build_run_args(
        command_template='codex exec {model} "Read your task from {prompt_file} and execute it."',
        model="--model gpt-5.6-terra -c model_reasoning_effort=low",
        prompt_file=Path("input/my prompt.txt"),
        os_name="nt",
    )

    assert isinstance(run_args, str)
    assert command_head == "codex"
    assert '"input/my prompt.txt"' in run_args or "my prompt.txt" in run_args


def test_build_run_args_unix_splits_correctly() -> None:
    run_args, command_head = _build_run_args(
        command_template='codex exec {model} "Read your task from {prompt_file} and execute it."',
        model="--model gpt-5.6-terra -c model_reasoning_effort=low",
        prompt_file=Path("input/prompt.txt"),
        os_name="posix",
    )

    assert isinstance(run_args, list)
    assert command_head == "codex"
    assert "input/prompt.txt" in " ".join(run_args)


def test_build_run_args_unix_model_expands_as_separate_args() -> None:
    run_args, _ = _build_run_args(
        "agent run {model} --file {prompt_file}",
        model="--model gpt-5.6-terra -c effort=low",
        prompt_file=Path("input/my prompt.txt"),
        os_name="posix",
    )

    assert isinstance(run_args, list)
    assert "--model" in run_args
    assert "gpt-5.6-terra" in run_args
    joined = " ".join(run_args)
    assert "my prompt.txt" in joined


def test_build_run_args_unix_path_with_spaces_quoted() -> None:
    run_args, command_head = _build_run_args(
        "tool --cfg {config_path}",
        config_path=Path("/tmp/my config/file.json"),
        os_name="posix",
    )

    assert isinstance(run_args, list)
    assert command_head == "tool"
    joined = " ".join(run_args)
    assert "my config/file.json" in joined


def test_windows_model_flags_stay_separate_arguments() -> None:
    run_args, _ = _build_run_args(
        'agy {model} --settings "{{\\"useG1Credits\\":false}}" -p "Read {prompt_file}."',
        model="--model gemini-4-hydrogen-low",
        prompt_file=Path("C:/Users/A B/p.md"),
        os_name="nt",
    )
    assert run_args == (
        'agy --model gemini-4-hydrogen-low --settings "{\\"useG1Credits\\":false}" '
        '-p "Read C:/Users/A B/p.md."'
    )


def test_executables_and_single_values_are_quoted_for_each_platform() -> None:
    assert quoted_command(r"C:\Program Files\agy.exe", os_name="nt") == (
        r'"C:\Program Files\agy.exe"'
    )
    assert quoted_command("/opt/my tools/agy", os_name="posix") == "'/opt/my tools/agy'"
    schema = '{"type": "object"}'
    assert one_argument(schema, os_name="nt") == schema
    assert one_argument(schema, os_name="posix") == '\'{"type": "object"}\''
    run_args, _ = _build_run_args(
        "claude --json-schema {schema} -p",
        schema=one_argument(schema, os_name="nt"),
        os_name="nt",
    )
    assert run_args == 'claude --json-schema "{\\"type\\": \\"object\\"}" -p'
