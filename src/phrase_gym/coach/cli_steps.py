import asyncio
import json
import os
import re
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from phrase_gym.coach.agents.ai_agent import _run_agent_cli, agent_failure
from phrase_gym.coach.agents.subprocess import SubprocessError, SubprocessResult
from phrase_gym.coach.paths import coach_cache_dir

STEP_TIMEOUT = 600
MAX_ANSWER_BYTES = 256 * 1024


class CliError(RuntimeError):
    pass


class AnswerError(CliError):
    """The CLI ran but its answer was unusable; the route itself is still available."""


def coach_workspace() -> Path:
    if configured := os.environ.get("PHRASE_GYM_COACH_WORKSPACE"):
        return Path(configured)
    checkout = Path(__file__).resolve().parents[3]
    if (checkout / "pyproject.toml").is_file() and (checkout / "src" / "phrase_gym").is_dir():
        return checkout
    return coach_cache_dir()


def attempts_root() -> Path:
    return coach_workspace() / ".phrase-gym-coach" / "attempts"


def write_step_files(attempt: Path, step: str, prompt: str, schema: dict[str, Any]) -> Path:
    attempt.mkdir(parents=True, mode=0o700, exist_ok=True)
    prompt_path = attempt / f"{step}-prompt.md"
    prompt_path.write_text(prompt, encoding="utf-8")
    (attempt / f"{step}-schema.json").write_text(json.dumps(schema), encoding="utf-8")
    return prompt_path


# Every CLI runs one step through the copied news-recap runner; adapters supply template values.
async def run_step(  # noqa: PLR0913
    agent: str,
    command_template: str,
    values: Mapping[str, str | Path | Callable[[Path], str]],
    prompt: str,
    *,
    attempt: Path,
    step: str,
    timeout: float,
    api_key_vars: list[str],
    error_line: re.Pattern[str],
    before_check: Callable[[SubprocessResult], None] | None = None,
) -> SubprocessResult:
    stop_event = threading.Event()
    try:
        result = await asyncio.to_thread(
            _run_agent_cli,
            prompt_file=attempt / f"{step}-prompt.md",
            stdout_path=attempt / f"{step}-stdout.log",
            stderr_path=attempt / f"{step}-stderr.log",
            timeout_seconds=int(timeout) or 1,
            command_template=command_template,
            values=values,
            api_key_vars=api_key_vars,
            log_label=f"{agent} {step}",
            error_line=error_line,
            stop_event=stop_event,
            prompt=prompt,
        )
    except asyncio.CancelledError:
        # The worker thread outlives the cancelled await; the event makes it stop the child.
        stop_event.set()
        raise
    except SubprocessError as error:
        raise CliError(f"{agent}: {error} (during {step})") from error
    if before_check:
        before_check(result)
    if failure := agent_failure(result, agent, error_line):
        raise CliError(f"{failure} (during {step})")
    return result


def json_envelope(stdout: str) -> dict[str, Any]:
    try:
        decoded = json.loads(stdout)
    except ValueError:
        return {}
    return decoded if isinstance(decoded, dict) else {}


def decode_object(content: str, label: str, step: str) -> dict[str, Any]:
    if len(content.encode()) > MAX_ANSWER_BYTES:
        raise AnswerError(f"{label} answer exceeded {MAX_ANSWER_BYTES} bytes during {step}")
    try:
        decoded = json.loads(content)
    except ValueError:
        raise AnswerError(f"{label} returned malformed JSON during {step}") from None
    if not isinstance(decoded, dict):
        raise AnswerError(f"{label} returned a non-object answer during {step}")
    return decoded
