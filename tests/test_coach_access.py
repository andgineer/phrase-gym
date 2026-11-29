import asyncio
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from phrase_gym.coach.access import (
    Access,
    AccessCheck,
    SubscriptionAccess,
    claude_status,
    codex_status,
    status_output,
)
from phrase_gym.coach.agents.config import _DEFAULT_AGENT_API_KEY_VARS
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.codex_cli import CodexCli
from tests import fake_cli

SUBSCRIBED = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        (json.dumps(SUBSCRIBED | {"subscriptionType": "pro"}), True),
        (json.dumps({"loggedIn": False}), False),
        (json.dumps(SUBSCRIBED | {"subscriptionType": "max", "apiProvider": "bedrock"}), False),
        (json.dumps({"loggedIn": True, "authMethod": "api_key"}), False),
        (json.dumps({"loggedIn": True, "authMethod": "console"}), False),
        (json.dumps(SUBSCRIBED), None),
        (json.dumps({"loggedIn": True, "authMethod": "oauth_token"}), None),
        ("error: unknown command 'auth'", None),
        ("", None),
    ],
)
def test_claude_login_status_is_read_only_when_it_is_conclusive(
    output: str, expected: bool | None
) -> None:
    access = claude_status(output)
    assert (access.available if access else None) == expected


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("Logged in using ChatGPT\n", True),
        ("Logged in using an API key - sk-proj-***\n", False),
        ("Not logged in\n", False),
        ("error: unrecognized subcommand 'login'", None),
    ],
)
def test_codex_login_status_is_read_only_when_it_is_conclusive(
    output: str, expected: bool | None
) -> None:
    access = codex_status(output)
    assert (access.available if access else None) == expected


def subscription(tmp_path: Path, vendor: str, **options: str) -> ClaudeCli | CodexCli:
    fake = str(fake_cli.executable(tmp_path, vendor, **options))
    if vendor == "claude":
        return ClaudeCli(fake, timeout=10, attempts=tmp_path / "attempts")
    return CodexCli(fake, timeout=10, attempts=tmp_path / "attempts")


def checked(
    cli: ClaudeCli | CodexCli, clock: Callable[[], float] = time.monotonic
) -> tuple[SubscriptionAccess, str]:
    route = "claude" if isinstance(cli, ClaudeCli) else "codex"
    check = AccessCheck.claude(cli) if route == "claude" else AccessCheck.codex(cli)
    return SubscriptionAccess({route: check}, ttl=600, clock=clock), route


@pytest.fixture(autouse=True)
def private_cli_homes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex-home"))


@pytest.fixture(params=["claude", "codex"])
def vendor(request: pytest.FixtureRequest) -> str:
    return request.param


def test_a_conclusive_login_status_needs_no_model_call_and_is_cached(
    tmp_path: Path, vendor: str
) -> None:
    cli = subscription(tmp_path, vendor)
    access, route = checked(cli)
    assert asyncio.run(access.check(route)).available
    assert asyncio.run(access.check(route)).available
    assert fake_cli.launches(Path(cli.executable)) == ["status"]


def test_an_inconclusive_status_is_settled_by_one_reply_ok_probe_on_the_pinned_model(
    tmp_path: Path, vendor: str
) -> None:
    cli = subscription(tmp_path, vendor, status="unknown")
    access, route = checked(cli)
    assert asyncio.run(access.check(route)) == Access(True, "answered the Reply OK check")
    assert asyncio.run(access.check(route)).available
    assert fake_cli.launches(Path(cli.executable)) == ["status", "probe"]
    assert list(cli.attempts.iterdir()) == []


def test_a_failed_probe_makes_the_subscription_unavailable_and_keeps_its_command(
    tmp_path: Path, vendor: str
) -> None:
    cli = subscription(tmp_path, vendor, status="unknown", failure="subscription-limit")
    access, route = checked(cli)
    result = asyncio.run(access.check(route))
    assert not result.available
    assert "usage limit reached" in result.reason and result.reason.endswith("(during probe)")
    [attempt] = cli.attempts.iterdir()
    command = (attempt / "probe-command.txt").read_text()
    model = "--model claude-opus-5-5 --effort medium"
    if vendor == "codex":
        model = "--model gpt-6.1-sol -c model_reasoning_effort=medium"
    assert model in command and command.endswith("'Reply OK'")


@pytest.mark.parametrize("status", ["logged-out", "api-key"])
def test_a_missing_login_or_an_api_key_is_unavailable_without_a_probe(
    tmp_path: Path, vendor: str, status: str
) -> None:
    cli = subscription(tmp_path, vendor, status=status)
    access, route = checked(cli)
    assert not asyncio.run(access.check(route)).available
    assert fake_cli.launches(Path(cli.executable)) == ["status"]


def test_a_missing_cli_is_unavailable(tmp_path: Path) -> None:
    access, route = checked(CodexCli("definitely-not-an-installed-cli"))
    assert asyncio.run(access.check(route)) == Access(False, "Codex CLI not found")


def test_the_cached_answer_expires_and_follows_login_changes_and_access_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "codex-home"
    home.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(home))
    now = [0.0]
    cli = subscription(tmp_path, "codex")
    access, route = checked(cli, clock=lambda: now[0])

    def checks() -> int:
        asyncio.run(access.check(route))
        return len(fake_cli.launches(Path(cli.executable)))

    assert checks() == 1
    now[0] = 599
    assert checks() == 1
    now[0] = 600
    assert checks() == 2
    (home / "auth.json").write_text("{}")
    assert checks() == 3
    os.utime(home / "auth.json", ns=(1, 1))
    assert checks() == 4
    assert checks() == 4
    access.unavailable(route, "Codex: usage limit reached")
    assert asyncio.run(access.check(route)) == Access(False, "Codex: usage limit reached")
    assert checks() == 4
    now[0] = 1200
    assert checks() == 5


def test_a_claude_relogin_clears_a_remembered_failure_but_routine_rewrites_do_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "claude-home"
    home.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    main = home / ".claude.json"
    main.write_text(json.dumps({"numStartups": 1, "oauthAccount": {"accountUuid": "a"}}))
    cli = subscription(tmp_path, "claude")
    access, route = checked(cli)
    access.unavailable(route, "Claude: usage limit reached")
    # Every Claude run rewrites its main config, which says nothing about the login.
    account = {"accountUuid": "a", "profileFetchedAt": 2, "ccOnboardingFlags": {"seen": True}}
    main.write_text(json.dumps({"numStartups": 2, "oauthAccount": account}))
    assert not asyncio.run(access.check(route)).available
    main.write_text('{"numStartups": 3, "oauthAccount": {"accountU')
    assert not asyncio.run(access.check(route)).available
    assert fake_cli.launches(Path(cli.executable)) == []
    main.write_text(json.dumps({"numStartups": 4, "oauthAccount": {"accountUuid": "b"}}))
    assert asyncio.run(access.check(route)).available
    assert fake_cli.launches(Path(cli.executable)) == ["status"]


def test_login_checks_receive_no_api_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = tmp_path / "env-names"
    script.write_text(f"#!{sys.executable}\nimport os\nprint(sorted(os.environ))\n")
    script.chmod(0o755)
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")
    for vendor in ("codex", "claude"):
        for name in _DEFAULT_AGENT_API_KEY_VARS[vendor]:
            monkeypatch.setenv(name, "secret")
        output = status_output([str(script)], vendor)
        assert output is not None and "PATH" in output and "SYSTEMROOT" in output
        assert not [name for name in _DEFAULT_AGENT_API_KEY_VARS[vendor] if f"'{name}'" in output]
