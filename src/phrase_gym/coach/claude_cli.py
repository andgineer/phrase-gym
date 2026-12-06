import json
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import Any

from phrase_gym.coach.agents.command_template import one_argument, quoted_command
from phrase_gym.coach.agents.config import (
    _DEFAULT_CLAUDE_CMD,
    CLAUDE_HOME_DENY,
    CLAUDE_MODEL,
)
from phrase_gym.coach.cli_steps import (
    STEP_TIMEOUT,
    AnswerError,
    CliError,
    attempts_root,
    decode_object,
    json_envelope,
    run_step,
    write_step_files,
)

# Claude prints its own errors as these stderr lines or as an error result envelope on stdout.
ERROR_LINE = re.compile(r'^(?:Error|API Error)\b.*$|^.*"is_error":\s*true.*$', re.M)


def rule_path(folder: PurePath) -> str:
    """Claude's permission-rule form of a path: C:\\Users becomes /c/Users."""
    if folder.drive:
        return "/" + "/".join([folder.drive.rstrip(":").lower(), *folder.parts[1:]])
    return folder.as_posix()


def claude_command(executable: str, temp_root: Path, home: Path) -> str:
    template = _DEFAULT_CLAUDE_CMD.replace("claude", quoted_command(executable), 1)
    if temp_root.is_relative_to(home):
        return template.replace(CLAUDE_HOME_DENY, "", 1)
    return template


def template_values(
    schema: dict[str, Any],
    os_name: str | None = None,
) -> dict[str, str | Path | Callable[[Path], str]]:
    return {
        "model": CLAUDE_MODEL,
        "schema": one_argument(json.dumps(schema), os_name),
        "read_folder": rule_path,
    }


@dataclass(frozen=True)
class ClaudeCli:
    executable: str = "claude"
    timeout: float = STEP_TIMEOUT
    attempts: Path = field(default_factory=attempts_root)

    @property
    def command_template(self) -> str:
        return claude_command(
            self.executable,
            Path(tempfile.gettempdir()).resolve(),
            Path.home().resolve(),
        )

    async def ask(
        self,
        attempt: Path,
        step: str,
        prompt: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        attempt = attempt.resolve()
        write_step_files(attempt, step, prompt, schema)
        result = await run_step(
            "Claude",
            self.command_template,
            template_values(schema),
            prompt,
            attempt=attempt,
            step=step,
            timeout=self.timeout,
            error_line=ERROR_LINE,
        )
        envelope = json_envelope(result.stdout_path.read_text(errors="replace", encoding="utf-8"))
        if envelope.get("is_error") or envelope.get("subtype") not in (None, "success"):
            detail = str(envelope.get("result") or envelope.get("subtype"))[:300]
            raise CliError(f"Claude: {detail} (during {step})")
        answer = envelope.get("structured_output")
        if not isinstance(answer, dict):
            raise AnswerError(f"Claude returned no structured answer during {step}")
        content = json.dumps(answer, ensure_ascii=False)
        (attempt / f"{step}-answer.json").write_text(content, encoding="utf-8")
        return decode_object(content, "Claude", step)
