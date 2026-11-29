import asyncio
import json
import os
import shutil
import subprocess
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

from phrase_gym.coach.agents.ai_agent import _child_env
from phrase_gym.coach.agents.config import _DEFAULT_AGENT_API_KEY_VARS
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.cli_steps import CliError
from phrase_gym.coach.codex_cli import CodexCli

STATUS_TIMEOUT = 30
PROBE_TIMEOUT = 120
ACCESS_TTL = 600
PROBE_PROMPT = "Reply OK"
PROBE_SCHEMA = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Access:
    available: bool
    reason: str


SubscriptionCli = ClaudeCli | CodexCli


def status_output(command: list[str], vendor: str) -> str | None:
    """The CLI's own login report, or None when the CLI is missing."""
    env = _child_env()
    for name in _DEFAULT_AGENT_API_KEY_VARS[vendor]:
        env.pop(name, None)
    try:
        done = subprocess.run(  # noqa: S603
            command,
            capture_output=True,
            text=True,
            timeout=STATUS_TIMEOUT,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except FileNotFoundError:
        return None
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return f"{done.stdout}\n{done.stderr}"


def claude_status(output: str) -> Access | None:
    try:
        status = json.loads(output)
    except ValueError:
        return None
    if not isinstance(status, dict) or "loggedIn" not in status:
        return None
    method = str(status.get("authMethod") or "")
    verdicts = [
        (not status["loggedIn"], Access(False, "not logged in")),
        (
            status.get("apiProvider", "firstParty") != "firstParty",
            Access(False, "signed in through a cloud provider, not a subscription"),
        ),
        (
            method == "claude.ai" and bool(status.get("subscriptionType")),
            Access(True, "signed in with a Claude subscription"),
        ),
        (
            "key" in method.lower() or method == "console",
            Access(False, "signed in with an API key, not a subscription"),
        ),
    ]
    return next((access for applies, access in verdicts if applies), None)


def codex_status(output: str) -> Access | None:
    if "Logged in using ChatGPT" in output:
        return Access(True, "signed in with ChatGPT")
    if "api key" in output.lower():
        return Access(False, "signed in with an API key, not a subscription")
    if "Not logged in" in output:
        return Access(False, "not logged in")
    return None


async def probe(cli: SubscriptionCli) -> Access:
    """One bounded Reply OK call with the preparation model's exact ID and effort."""
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    attempt = cli.attempts / f"{stamp}-access-probe"
    try:
        await replace(cli, timeout=PROBE_TIMEOUT).ask(
            attempt,
            "probe",
            PROBE_PROMPT,
            PROBE_SCHEMA,
        )
    except (CliError, OSError) as error:
        return Access(False, str(error))
    shutil.rmtree(attempt, ignore_errors=True)
    return Access(True, "answered the Reply OK check")


def config_home(variable: str, default: str) -> Path:
    return Path(os.environ.get(variable) or Path.home() / default)


@dataclass(frozen=True)
class AccessCheck:
    status: Callable[[], Access | None]
    probe: Callable[[], Awaitable[Access]]
    # Login and configuration files whose change makes a cached answer stale.
    files: Callable[[], tuple[Path, ...]]

    @classmethod
    def claude(cls, cli: SubscriptionCli) -> Self:
        def status() -> Access | None:
            output = status_output([cli.executable, "auth", "status", "--json"], "claude")
            return (
                Access(False, "Claude CLI not found") if output is None else claude_status(output)
            )

        def files() -> tuple[Path, ...]:
            home = config_home("CLAUDE_CONFIG_DIR", ".claude")
            return (home / ".credentials.json", home / "settings.json")

        return cls(status, lambda: probe(cli), files)

    @classmethod
    def codex(cls, cli: SubscriptionCli) -> Self:
        def status() -> Access | None:
            output = status_output([cli.executable, "login", "status"], "codex")
            return Access(False, "Codex CLI not found") if output is None else codex_status(output)

        def files() -> tuple[Path, ...]:
            home = config_home("CODEX_HOME", ".codex")
            return (home / "auth.json", home / "config.toml")

        return cls(status, lambda: probe(cli), files)


def fingerprint(files: tuple[Path, ...]) -> tuple[tuple[str, int | None], ...]:
    return tuple((str(path), path.stat().st_mtime_ns if path.exists() else None) for path in files)


class SubscriptionAccess:
    """Checks each subscription lazily and keeps the answer briefly for this Coach session."""

    def __init__(
        self,
        checks: Mapping[str, AccessCheck],
        ttl: float = ACCESS_TTL,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.checks = checks
        self.ttl = ttl
        self.clock = clock
        self._known: dict[str, tuple[float, tuple, Access]] = {}

    async def check(self, route: str) -> Access:
        check = self.checks[route]
        files = fingerprint(check.files())
        if known := self._known.get(route):
            checked_at, seen_files, access = known
            if seen_files == files and self.clock() - checked_at < self.ttl:
                return access
        access = await asyncio.to_thread(check.status) or await check.probe()
        self._known[route] = (self.clock(), files, access)
        return access

    def forget(self, route: str) -> None:
        self._known.pop(route, None)
