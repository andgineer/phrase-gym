import plistlib
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from phrase_gym.deploy.launchd import LABEL, LaunchAgent
from phrase_gym.deploy.service import Service, ServiceError
from phrase_gym.deploy.systemd import UNIT, UserUnit


def service(tmp_path: Path, url: str = "http://127.0.0.1:8941") -> Service:
    return Service(
        description="Phrase Gym Coach",
        program=(str(tmp_path / "tool bin" / "phrase-gym-coach"), "--url", url, "--cli", "claude"),
        environment={
            "PATH": "/opt/homebrew/bin:/Users/learner/.local/bin:/usr/bin",
            "PHRASE_GYM_COACH_WORKSPACE": "/Users/learner/coach 100%",
        },
        log=tmp_path / "workspace" / "logs" / "coach-service.log",
    )


class FakeLaunchctl:
    """launchd keeps reporting a booted-out job as loaded for `linger` more print calls."""

    def __init__(self, *, linger: int = 0):
        self.calls: list[list[str]] = []
        self.loaded = False
        self.stopping = False
        self.linger = linger
        self.failures: dict[str, subprocess.CompletedProcess[str]] = {}

    def __call__(self, command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        command = list(command)
        self.calls.append(command)
        verb = command[1]
        if verb in self.failures:
            return self.failures[verb]
        if verb == "bootout":
            self.stopping = True
        elif verb == "bootstrap":
            self.loaded = True
        elif verb == "print":
            if self.stopping and self.linger:
                self.linger -= 1
            elif self.stopping:
                self.loaded = self.stopping = False
            return subprocess.CompletedProcess(command, 0 if self.loaded else 113, "", "")
        return subprocess.CompletedProcess(command, 0, "", "")


def agent(tmp_path: Path, launchctl: FakeLaunchctl, sleeps: list[float]) -> LaunchAgent:
    return LaunchAgent(tmp_path / "LaunchAgents", 501, launchctl, sleeps.append)


def test_launch_agent_keeps_coach_alive_with_install_time_path_and_private_log(tmp_path):
    launchctl = FakeLaunchctl()
    path = agent(tmp_path, launchctl, []).install(service(tmp_path))
    assert path == tmp_path / "LaunchAgents" / f"{LABEL}.plist"
    assert plistlib.loads(path.read_bytes()) == {
        "Label": LABEL,
        "ProgramArguments": [
            str(tmp_path / "tool bin" / "phrase-gym-coach"),
            "--url",
            "http://127.0.0.1:8941",
            "--cli",
            "claude",
        ],
        "EnvironmentVariables": {
            "PATH": "/opt/homebrew/bin:/Users/learner/.local/bin:/usr/bin",
            "PHRASE_GYM_COACH_WORKSPACE": "/Users/learner/coach 100%",
        },
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(tmp_path / "workspace" / "logs" / "coach-service.log"),
        "StandardErrorPath": str(tmp_path / "workspace" / "logs" / "coach-service.log"),
    }
    assert launchctl.calls == [
        ["launchctl", "print", f"gui/501/{LABEL}"],
        ["launchctl", "enable", f"gui/501/{LABEL}"],
        ["launchctl", "bootstrap", "gui/501", str(path)],
    ]


def test_reinstalling_the_launch_agent_waits_for_the_old_job_then_replaces_it(tmp_path):
    launchctl = FakeLaunchctl()
    sleeps: list[float] = []
    launch_agent = agent(tmp_path, launchctl, sleeps)
    launch_agent.install(service(tmp_path))
    launchctl.calls.clear()
    launchctl.linger = 2
    path = launch_agent.install(service(tmp_path, "http://127.0.0.1:8001"))
    target = f"gui/501/{LABEL}"
    assert launchctl.calls == [
        ["launchctl", "print", target],
        ["launchctl", "bootout", target],
        ["launchctl", "print", target],
        ["launchctl", "print", target],
        ["launchctl", "print", target],
        ["launchctl", "enable", target],
        ["launchctl", "bootstrap", "gui/501", str(path)],
    ]
    assert len(sleeps) == 2
    assert "http://127.0.0.1:8001" in plistlib.loads(path.read_bytes())["ProgramArguments"]
    assert launchctl.loaded


def test_uninstalling_the_launch_agent_stops_it_and_removes_only_its_file(tmp_path):
    launchctl = FakeLaunchctl()
    launch_agent = agent(tmp_path, launchctl, [])
    path = launch_agent.install(service(tmp_path))
    neighbour = path.parent / "com.example.other.plist"
    neighbour.write_text("keep", encoding="utf-8")
    launchctl.calls.clear()
    assert launch_agent.uninstall() == path
    assert not path.exists()
    assert neighbour.read_text(encoding="utf-8") == "keep"
    assert ["launchctl", "bootout", f"gui/501/{LABEL}"] in launchctl.calls
    assert not launchctl.loaded


def test_uninstalling_without_a_launch_agent_changes_nothing(tmp_path):
    launchctl = FakeLaunchctl()
    assert agent(tmp_path, launchctl, []).uninstall() is None
    assert launchctl.calls == [["launchctl", "print", f"gui/501/{LABEL}"]]
    assert not (tmp_path / "LaunchAgents").exists()


def test_a_refused_bootstrap_reports_launchctls_reason(tmp_path):
    launchctl = FakeLaunchctl()
    launchctl.failures["bootstrap"] = subprocess.CompletedProcess(
        ["launchctl", "bootstrap"], 5, "", "Bootstrap failed: 5: Input/output error\n"
    )
    launch_agent = agent(tmp_path, launchctl, [])
    with pytest.raises(ServiceError, match="Bootstrap failed: 5: Input/output error"):
        launch_agent.install(service(tmp_path))
    assert not launch_agent.path.exists()


def test_a_job_that_never_stops_is_reported_instead_of_replaced(tmp_path):
    launchctl = FakeLaunchctl(linger=10_000)
    launchctl.loaded = True
    sleeps: list[float] = []
    with pytest.raises(ServiceError, match="still runs"):
        agent(tmp_path, launchctl, sleeps).install(service(tmp_path))
    assert ["launchctl", "bootstrap", "gui/501"] not in [call[:3] for call in launchctl.calls]
    assert sum(sleeps) == pytest.approx(10)


class FakeSystemctl:
    def __init__(self):
        self.calls: list[list[str]] = []
        self.failure: subprocess.CompletedProcess[str] | None = None

    def __call__(self, command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(command))
        if self.failure:
            return self.failure
        return subprocess.CompletedProcess(list(command), 0, "", "")


@pytest.mark.skipif(sys.platform == "win32", reason="systemd unit files name POSIX paths")
def test_user_unit_restarts_coach_with_install_time_path_and_private_log(tmp_path):
    systemctl = FakeSystemctl()
    path = UserUnit(tmp_path / "config", systemctl).install(service(tmp_path))
    assert path == tmp_path / "config" / "systemd" / "user" / UNIT
    executable = tmp_path / "tool bin" / "phrase-gym-coach"
    log = tmp_path / "workspace" / "logs" / "coach-service.log"
    assert path.read_text(encoding="utf-8").splitlines() == [
        "[Unit]",
        "Description=Phrase Gym Coach",
        "",
        "[Service]",
        "Type=simple",
        f'ExecStart="{executable}" "--url" "http://127.0.0.1:8941" "--cli" "claude"',
        'Environment="PATH=/opt/homebrew/bin:/Users/learner/.local/bin:/usr/bin"',
        'Environment="PHRASE_GYM_COACH_WORKSPACE=/Users/learner/coach 100%%"',
        "Restart=always",
        "RestartSec=5",
        f"StandardOutput=append:{log}",
        f"StandardError=append:{log}",
        "",
        "[Install]",
        "WantedBy=default.target",
    ]
    assert systemctl.calls == [
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "enable", UNIT],
        ["systemctl", "--user", "restart", UNIT],
    ]


def test_user_unit_escapes_quotes_dollars_and_specifiers_in_the_command(tmp_path):
    systemctl = FakeSystemctl()
    unusual = Service("Phrase Gym Coach", ('/a "b"/$HOME%/phrase-gym-coach',), {}, tmp_path / "l")
    path = UserUnit(tmp_path, systemctl).install(unusual)
    assert (
        'ExecStart="/a \\"b\\"/$$HOME%%/phrase-gym-coach"'
        in path.read_text(encoding="utf-8").splitlines()
    )


def test_reinstalling_the_user_unit_replaces_the_running_process(tmp_path):
    systemctl = FakeSystemctl()
    unit = UserUnit(tmp_path, systemctl)
    unit.install(service(tmp_path))
    systemctl.calls.clear()
    path = unit.install(service(tmp_path, "http://127.0.0.1:8001"))
    assert '"http://127.0.0.1:8001"' in path.read_text(encoding="utf-8")
    assert systemctl.calls[-1] == ["systemctl", "--user", "restart", UNIT]


def test_uninstalling_the_user_unit_stops_disables_and_forgets_it(tmp_path):
    systemctl = FakeSystemctl()
    unit = UserUnit(tmp_path, systemctl)
    path = unit.install(service(tmp_path))
    systemctl.calls.clear()
    assert unit.uninstall() == path
    assert not path.exists()
    assert systemctl.calls == [
        ["systemctl", "--user", "disable", "--now", UNIT],
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "reset-failed", UNIT],
    ]


def test_uninstalling_without_a_user_unit_runs_nothing(tmp_path):
    systemctl = FakeSystemctl()
    assert UserUnit(tmp_path, systemctl).uninstall() is None
    assert systemctl.calls == []


def test_an_unreachable_user_manager_reports_systemctls_reason(tmp_path):
    systemctl = FakeSystemctl()
    systemctl.failure = subprocess.CompletedProcess(
        ["systemctl", "--user", "daemon-reload"], 1, "", "Failed to connect to bus: No medium found"
    )
    with pytest.raises(ServiceError, match="daemon-reload failed .*No medium found"):
        UserUnit(tmp_path, systemctl).install(service(tmp_path))
