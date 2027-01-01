import json
import re
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from phrase_gym.coach.agents.subprocess import SubprocessResult


def read_text_safe(path: Path) -> str:
    try:
        return path.read_text("utf-8", errors="replace").strip()
    except OSError:
        return ""


# agy reports the remaining quota window as "Resets in 103h45m22s".
_RESET_IN_RE = re.compile(
    r"Resets? in\s+(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?",
    re.IGNORECASE,
)


def parse_reset_in(text: str) -> timedelta | None:
    match = _RESET_IN_RE.search(text)
    if match is None or not any(match.groups()):
        return None
    days, hours, minutes, seconds = (int(g or 0) for g in match.groups())
    return timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


def format_duration(delta: timedelta) -> str:
    total = int(delta.total_seconds())
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    parts = [f"{days}d", f"{hours}h", f"{minutes}m"] if days else [f"{hours}h", f"{minutes}m"]
    return " ".join(p for p in parts if not p.startswith("0")) or "less than a minute"


class KnownError(NamedTuple):
    pattern: re.Pattern[str]
    summary: str | Callable[[str], str]
    negated_by: re.Pattern[str] | None = None


def first_summary(text: str, known_errors: Iterable[KnownError]) -> str | None:
    for pattern, summary, negated_by in known_errors:
        if pattern.search(text) and not (negated_by and negated_by.search(text)):
            return summary(text) if callable(summary) else summary
    return None


# Claude states "resets 6pm (Europe/Belgrade)"; Codex states "try again at Nov 13th, 4:58 PM".
_RESET_AT_RE = re.compile(r"\bresets (?!in\b)([^·|\"\n]{1,60})|try again at ([^.\"\n]{1,60})", re.I)


def _quota_summary(text: str) -> str:
    if match := _RESET_AT_RE.search(text):
        when = (match[1] or match[2]).strip()
    elif delta := parse_reset_in(text):
        reset_at = datetime.now().astimezone() + delta
        when = f"{reset_at:%Y-%m-%d %H:%M %Z} (in {format_duration(delta)})"
    else:
        return "usage limit reached; submit the text again later"
    return f"usage limit reached; submit the text again after {when}"


_KNOWN_ERRORS = [
    KnownError(
        re.compile(
            r"\busage limit\b|\bhit your (?:[\w-]+ )?limit\b|\bquota\b|upgrade your subscription",
            re.IGNORECASE,
        ),
        _quota_summary,
    ),
    KnownError(
        re.compile(
            r"\bnot logged in(?:to Antigravity)?\b|please run /login|\bcodex login\b"
            r"|\binvalid api key\b"
            r"|\bunauthorized\b|\boauth token\b.{0,40}\b(?:expired|revoked)\b",
            re.IGNORECASE,
        ),
        "not logged in; log in to the CLI in a terminal, then submit the text again",
    ),
    KnownError(
        re.compile(
            r"credit balance.{0,20}(too low|insufficient)|insufficient.{0,20}(funds|credits)",
            re.IGNORECASE,
        ),
        "credit balance too low; Coach uses only the subscription login",
    ),
    KnownError(
        re.compile(r"OverloadedError|overloaded_error|No capacity available", re.IGNORECASE),
        "service overloaded; submit the text again later",
    ),
    KnownError(
        # A bare 429 also matches PIDs and trace ids in agent logs.
        re.compile(
            r"rate.?limit|too many requests|\b(status|code|http)\b\W{0,10}429"
            r"|exhausted your capacity",
            re.IGNORECASE,
        ),
        "rate limit hit; submit the text again later",
    ),
]


def _summarise_stderr(text: str) -> str | None:
    return first_summary(text, _KNOWN_ERRORS)


# Transcripts echo the prompt and learner text, so only the CLI's own error lines are read.
def _summarise_output(result: SubprocessResult, error_line: re.Pattern[str]) -> str | None:
    for path in (result.stderr_path, result.stdout_path):
        text = "\n".join(error_line.findall(read_text_safe(path)))
        if text:
            summary = _summarise_stderr(text)
            if summary:
                return summary
    return None


def agent_failure(
    result: SubprocessResult,
    agent: str,
    error_line: re.Pattern[str],
) -> str | None:
    summary = _summarise_output(result, error_line)
    if result.exit_code == 0:
        try:
            stdout_empty = not result.stdout_path.read_text("utf-8").strip()
        except OSError:
            stdout_empty = True
        return (
            f"{agent}: no output produced{f': {summary}' if summary else ''}"
            if stdout_empty
            else None
        )
    if result.timed_out:
        return f"{agent}: agent timed out{f' ({summary})' if summary else ''}"
    if result.output_exceeded:
        return f"{agent}: agent exceeded the output limit"
    if summary:
        return f"{agent}: {summary}"
    detail = _error_detail(result, error_line)
    return f"{agent}: agent exit code {result.exit_code}{f': {detail}' if detail else ''}"


# Only the CLI's own error lines are shown; a JSON result envelope contributes its message.
def _error_detail(result: SubprocessResult, error_line: re.Pattern[str]) -> str:
    for path in (result.stderr_path, result.stdout_path):
        for line in error_line.findall(read_text_safe(path)):
            try:
                envelope = json.loads(line)
            except ValueError:
                envelope = None
            text = line
            if isinstance(envelope, dict):
                text = str(envelope.get("result") or envelope.get("error") or "")
            if text.strip():
                return text.strip()[:300]
    return ""
