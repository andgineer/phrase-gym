"""Antigravity (agy) failure classification copied from news-recap's runner."""

import re
from datetime import datetime, timedelta

from phrase_gym.coach.agents.cli_errors import (
    KnownError,
    first_summary,
    format_duration,
    parse_reset_in,
    read_text_safe,
)
from phrase_gym.coach.agents.subprocess import SubprocessResult

# agy logs "You are not logged into Antigravity" on every start, before it
# refreshes the keyring token — the message only means anything if the run never
# went on to report a successful auth.
_AUTH_SUCCEEDED = re.compile(
    r"silent auth succeeded|authenticated successfully|authenticated via keyring",
    re.IGNORECASE,
)

_DAILY_WINDOW = timedelta(hours=24)

AGY_MODEL_REJECTED = re.compile(r"invalid model selection|requires --effort", re.IGNORECASE)


def _quota_summary(text: str) -> str:
    delta = parse_reset_in(text)
    if delta is None:
        return (
            "Antigravity quota exhausted, no reset time reported — "
            "switch Coach (--cli claude|codex) or upgrade the plan"
        )
    reset_at = datetime.now().astimezone() + delta
    window = "weekly" if delta > _DAILY_WINDOW else "daily"
    advice = (
        "retrying today will not help"
        if delta > _DAILY_WINDOW
        else "retry after the reset or reduce the workload"
    )
    return (
        f"Antigravity {window} quota exhausted — resets in {format_duration(delta)}, "
        f"around {reset_at:%Y-%m-%d %H:%M %Z}; {advice}. "
        "Switch Coach (--cli claude|codex) or upgrade the Antigravity plan"
    )


_KNOWN_ERRORS = [
    KnownError(
        re.compile(r"Individual quota reached|upgrade your subscription", re.IGNORECASE),
        _quota_summary,
    ),
    KnownError(
        re.compile(r"not logged into Antigravity|You are not logged in", re.IGNORECASE),
        "Not logged into Antigravity — run: agy login",
        _AUTH_SUCCEEDED,
    ),
    KnownError(
        AGY_MODEL_REJECTED,
        "Invalid model/effort selection — no free Antigravity model replaced it",
    ),
    KnownError(
        re.compile(r"RetryableQuotaError:.*exhausted your capacity", re.IGNORECASE),
        "Antigravity API quota exhausted (rate limit) — reduce parallelism or wait",
    ),
    KnownError(
        # A bare 429 also matches PIDs and trace ids in agent logs.
        re.compile(
            r"rate.?limit|too many requests|\b(status|code|http)\b\W{0,10}429",
            re.IGNORECASE,
        ),
        "API rate limit hit — reduce parallelism or wait",
    ),
]


def _summarise_output(result: SubprocessResult) -> str | None:
    for path in (result.stderr_path, result.stdout_path):
        text = read_text_safe(path)
        if text:
            summary = first_summary(text, _KNOWN_ERRORS)
            if summary:
                return summary
    return None


def agy_failure(result: SubprocessResult, agent: str) -> str | None:
    if result.exit_code == 0:
        try:
            stdout_empty = not result.stdout_path.read_text("utf-8").strip()
        except OSError:
            stdout_empty = True
        if not stdout_empty:
            return None
        summary = _summarise_output(result)
        detail = f": {summary}" if summary else " — run the agent interactively to check quota/auth"
        return f"{agent}: no output produced{detail}"
    summary = _summarise_output(result)
    if result.timed_out:
        return f"{agent}: agent timed out{f' ({summary})' if summary else ''}"
    if result.output_exceeded:
        return f"{agent}: agent exceeded the output limit"
    if summary:
        return f"{agent}: {summary}"
    return f"{agent}: agent exit code {result.exit_code}"
