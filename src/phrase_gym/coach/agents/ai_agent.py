import re
import shlex
import tempfile
import threading
from collections.abc import Callable, Mapping
from pathlib import Path

from phrase_gym.coach.agents.antigravity import inject_agy_log_file
from phrase_gym.coach.agents.command_template import build_run_args
from phrase_gym.coach.agents.config import agent_env
from phrase_gym.coach.agents.prompt_delivery import with_prompt
from phrase_gym.coach.agents.subprocess import SubprocessError, SubprocessResult, run_subprocess

MAX_OUTPUT_BYTES = 8 * 1024 * 1024


def _run_agent_cli(  # noqa: PLR0913
    *,
    prompt_file: Path,
    stdout_path: Path,
    stderr_path: Path,
    timeout_seconds: int,
    command_template: str,
    values: Mapping[str, str | Path | Callable[[Path], str]],
    log_label: str = "",
    error_line: re.Pattern[str] | None = None,
    stop_event: threading.Event | None = None,
    prompt: str | None = None,
) -> SubprocessResult:
    env = agent_env()
    task = prompt if prompt is not None else prompt_file.read_text("utf-8")
    command_head = command_template.split(maxsplit=1)[0]
    # As in news-recap: logs stay with the attempt, the CLI runs in a fresh empty folder so no
    # repository instructions load, and any prompt file it reads lives in that folder. A callable
    # value is rendered from that folder.
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            tmp = Path(tmpdir).resolve()
            task_file = tmp / "input" / "task_prompt.txt"
            task_file.parent.mkdir()
            task_file.write_text(task, "utf-8")
            rendered = {
                key: value(tmp) if callable(value) else value for key, value in values.items()
            }
            run_args, command_head = build_run_args(
                command_template,
                os_name=None,
                prompt_file=task_file,
                **{"model": "", **rendered},
            )

            # Coach may run a CLI from a full path, so its base name decides.
            command_name = Path(command_head).stem.lower()
            if command_name == "codex":
                run_args = _inject_skip_git_flag(run_args)
            elif command_name == "agy":
                run_args = inject_agy_log_file(run_args, stderr_path)
            delivery = "file"
            if prompt is not None:
                run_args, delivery = with_prompt(run_args, command_head, prompt, task_file)

            cmd_line = run_args if isinstance(run_args, str) else shlex.join(run_args)
            trail = stdout_path.name.removesuffix("stdout.log")
            stdout_path.with_name(f"{trail}command.txt").write_text(cmd_line, "utf-8")
            stdout_path.with_name(f"{trail}delivery.txt").write_text(delivery, "utf-8")

            return run_subprocess(
                run_args=run_args,
                env=env,
                cwd=tmp,
                timeout_seconds=timeout_seconds,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
                log_label=log_label,
                monitor_stderr=command_name != "agy",
                stop_event=stop_event,
                max_output_bytes=MAX_OUTPUT_BYTES,
                error_line=error_line,
            )
    except FileNotFoundError as error:
        raise SubprocessError(
            f"Agent command not found: {command_head}",
            transient=False,
        ) from error
    except OSError as error:
        raise SubprocessError(
            f"Agent failed to start: {error}",
            transient=True,
        ) from error


def _inject_skip_git_flag(run_args: str | list[str]) -> str | list[str]:
    flag = "--skip-git-repo-check"
    if isinstance(run_args, list):
        if flag not in run_args:
            try:
                idx = run_args.index("exec") + 1
            except ValueError:
                idx = 1
            run_args = [*run_args[:idx], flag, *run_args[idx:]]
        return run_args
    if flag not in run_args:
        # The executable may be a quoted full path such as "C:\\Tools\\codex.exe".
        run_args = re.sub(r'^("[^"]*"|\S+)\s+exec\b', rf"\g<0> {flag}", run_args, count=1)
    return run_args
