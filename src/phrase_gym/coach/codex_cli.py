import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from phrase_gym.coach.agents.config import (
    _DEFAULT_AGENT_API_KEY_VARS,
    _DEFAULT_CODEX_CMD,
    CODEX_MODEL,
)
from phrase_gym.coach.cli_steps import (
    STEP_TIMEOUT,
    AnswerError,
    attempts_root,
    decode_object,
    run_step,
    write_step_files,
)

# The transcript echoes the prompt and learner text, so only Codex's own error lines count.
ERROR_LINE = re.compile(r"^ERROR:.*$", re.M)


@dataclass(frozen=True)
class CodexCli:
    executable: str = "codex"
    timeout: float = STEP_TIMEOUT
    attempts: Path = field(default_factory=attempts_root)

    @property
    def command_template(self) -> str:
        return _DEFAULT_CODEX_CMD.replace("codex", shlex.quote(self.executable), 1)

    def template_values(self, attempt: Path, step: str) -> dict[str, str | Path]:
        return {
            "model": CODEX_MODEL,
            "schema_file": attempt / f"{step}-schema.json",
            "answer_file": attempt / f"{step}-answer.json",
        }

    async def ask(
        self,
        attempt: Path,
        step: str,
        prompt: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        attempt = attempt.resolve()
        write_step_files(attempt, step, prompt, schema)
        answer = attempt / f"{step}-answer.json"
        answer.unlink(missing_ok=True)
        await run_step(
            "Codex",
            self.command_template,
            self.template_values(attempt, step),
            prompt,
            attempt=attempt,
            step=step,
            cwd=attempt,
            timeout=self.timeout,
            api_key_vars=_DEFAULT_AGENT_API_KEY_VARS["codex"],
            error_line=ERROR_LINE,
        )
        content = answer.read_text(errors="replace") if answer.is_file() else ""
        if not content.strip():
            raise AnswerError(f"Codex returned no answer (during {step})")
        return decode_object(content, "Codex", step)
