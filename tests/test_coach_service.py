import json
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from phrase_gym.coach import main as coach_cli
from phrase_gym.deploy import coach_service
from phrase_gym.deploy.coach_service import (
    coach_executable,
    install_coach_service,
    service_manager,
    uninstall_coach_service,
)
from phrase_gym.deploy.launchd import LaunchAgent
from phrase_gym.deploy.service import Service, ServiceError
from phrase_gym.deploy.systemd import UserUnit


def installed_command(tmp_path: Path) -> Path:
    command = tmp_path / "tool" / "bin" / "phrase-gym-coach"
    command.parent.mkdir(parents=True)
    command.write_text("#!/bin/sh\n")
    return command


def test_the_service_runs_this_installed_coach_with_only_path_and_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:/usr/bin")
    monkeypatch.setenv("PHRASE_GYM_COACH_WORKSPACE", str(tmp_path / "chosen"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-token")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-token")
    command = installed_command(tmp_path)
    service = coach_service.coach_service("http://127.0.0.1:8941", "codex", command)
    assert service.program == (str(command), "--url", "http://127.0.0.1:8941", "--cli", "codex")
    assert service.environment == {
        "PATH": "/opt/homebrew/bin:/usr/bin",
        "PHRASE_GYM_COACH_WORKSPACE": str(tmp_path / "chosen"),
    }
    assert service.log == tmp_path / "chosen" / "logs" / "coach-service.log"
    assert coach_service.coach_service("http://127.0.0.1:8941", None, command).program == (
        str(command),
        "--url",
        "http://127.0.0.1:8941",
    )


def test_without_an_override_the_service_logs_in_the_per_user_data_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("PHRASE_GYM_COACH_WORKSPACE")
    monkeypatch.setattr(coach_service, "coach_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(coach_service, "coach_workspace", lambda: tmp_path / "cache")
    service = coach_service.coach_service("http://127.0.0.1:8000", None, Path("/bin/coach"))
    assert set(service.environment) == {"PATH"}
    assert service.log == tmp_path / "data" / "logs" / "coach-service.log"
    assert not service.log.is_relative_to(Path(__file__).resolve().parents[1])


def test_a_relative_workspace_is_kept_absolute_for_the_service(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PHRASE_GYM_COACH_WORKSPACE", "relative")
    service = coach_service.coach_service("http://127.0.0.1:8000", None, Path("/bin/coach"))
    assert service.environment["PHRASE_GYM_COACH_WORKSPACE"] == str(tmp_path / "relative")


def test_the_executable_is_the_running_command_or_its_environments_command(tmp_path):
    command = installed_command(tmp_path)
    python = command.parent / "python"
    assert coach_executable(str(command), "/usr/bin/python3") == command
    assert coach_executable(str(tmp_path / "main.py"), str(python)) == command
    with pytest.raises(ServiceError, match="installed phrase-gym-coach command"):
        coach_executable(str(tmp_path / "main.py"), "/nowhere/bin/python")


def test_each_platform_gets_its_own_per_user_service_manager(tmp_path):
    mac = service_manager("darwin", tmp_path, {})
    assert isinstance(mac, LaunchAgent)
    assert mac.path.parent == tmp_path / "Library" / "LaunchAgents"
    linux = service_manager("linux", tmp_path, {})
    assert isinstance(linux, UserUnit)
    assert linux.path.parent == tmp_path / ".config" / "systemd" / "user"
    chosen = service_manager("linux", tmp_path, {"XDG_CONFIG_HOME": str(tmp_path / "xdg")})
    assert isinstance(chosen, UserUnit)
    assert chosen.path.parent == tmp_path / "xdg" / "systemd" / "user"


def test_an_unsupported_platform_is_refused_clearly(tmp_path):
    with pytest.raises(ServiceError, match="macOS launchd or Linux systemd; on win32"):
        service_manager("win32", tmp_path, {})


class RecordingManager:
    def __init__(self, installed: Path | None = None):
        self.installed = installed
        self.services: list[Service] = []

    def install(self, service: Service) -> Path:
        self.services.append(service)
        self.installed = Path("/home/learner/unit.service")
        return self.installed

    def uninstall(self) -> Path | None:
        removed, self.installed = self.installed, None
        return removed


class Distribution:
    def __init__(self, direct_url: dict | None):
        self.direct_url = direct_url

    def read_text(self, name: str) -> str | None:
        assert name == "direct_url.json"
        return None if self.direct_url is None else json.dumps(self.direct_url)


@pytest.mark.parametrize(
    ("direct_url", "editable"),
    [
        ({"url": "file:///src/phrase-gym", "dir_info": {"editable": True}}, True),
        ({"url": "file:///src/phrase-gym", "dir_info": {}}, False),
        ({"url": "file:///w/phrase_gym-0.3.0-py3-none-any.whl", "archive_info": {}}, False),
        (None, False),
    ],
)
def test_only_an_editable_install_counts_as_a_source_checkout(monkeypatch, direct_url, editable):
    monkeypatch.setattr(coach_service, "distribution", lambda name: Distribution(direct_url))
    assert coach_service.editable_install() is editable


def test_a_missing_distribution_is_not_a_source_checkout(monkeypatch):
    def missing(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(coach_service, "distribution", missing)
    assert coach_service.editable_install() is False


def test_install_from_a_source_checkout_is_refused_before_anything_is_written(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(sys, "argv", [str(installed_command(tmp_path)), "install"])
    monkeypatch.setattr(coach_service, "editable_install", lambda: True)
    manager = RecordingManager()
    with pytest.raises(ServiceError, match="runs from a source checkout.*uv tool install"):
        install_coach_service("http://127.0.0.1:8941", None, manager)
    assert manager.services == []
    assert not (tmp_path / "coach-workspace").exists()


def test_install_reports_the_service_file_log_and_removal(tmp_path, monkeypatch):
    command = installed_command(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(command), "install"])
    monkeypatch.setattr(coach_service, "editable_install", lambda: False)
    manager = RecordingManager()
    report = install_coach_service("http://127.0.0.1:8941", None, manager)
    log = tmp_path / "coach-workspace" / "logs" / "coach-service.log"
    assert manager.services[0].log == log
    assert log.parent.is_dir()
    assert report.splitlines() == [
        "Coach now runs in the background and starts again after a restart or a crash.",
        "Service file: /home/learner/unit.service",
        f"Runs: {command}",
        f"Log: {log}",
        "It uses this terminal's PATH; install again after installing or moving a CLI.",
        "Remove it with: phrase-gym-coach uninstall",
    ]


def test_uninstall_reports_removal_or_that_nothing_was_installed():
    manager = RecordingManager(Path("/home/learner/unit.service"))
    assert uninstall_coach_service(manager) == (
        "Removed Coach's background service (/home/learner/unit.service). "
        "Coach's voices, attempts and logs and Phrase Gym's data stay in place."
    )
    assert uninstall_coach_service(manager) == (
        "No Coach background service is installed; nothing to remove."
    )


@pytest.mark.parametrize(
    "arguments",
    [
        ["install", "--url", "http://localhost:8941", "--cli", "claude"],
        ["--url", "http://localhost:8941", "--cli", "claude", "install"],
        [
            "--url",
            "http://localhost:1",
            "install",
            "--url",
            "http://localhost:8941/",
            "--cli",
            "claude",
        ],
    ],
)
def test_install_passes_the_learners_options_to_the_service(monkeypatch, capsys, arguments):
    installed = []
    monkeypatch.setattr(
        coach_cli, "install_coach_service", lambda url, cli: installed.append((url, cli)) or "done"
    )
    monkeypatch.setattr(coach_cli, "run_coach", lambda *args, **kwargs: pytest.fail("worker"))
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", *arguments])
    coach_cli.main()
    assert installed == [("http://localhost:8941", "claude")]
    assert capsys.readouterr().out == "done\n"


def test_install_defaults_to_the_local_server_and_the_settings_provider(monkeypatch):
    installed = []
    monkeypatch.setattr(
        coach_cli, "install_coach_service", lambda url, cli: installed.append((url, cli)) or ""
    )
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", "install"])
    coach_cli.main()
    assert installed == [("http://127.0.0.1:8000", None)]


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["install", "--url", "http://example.com:8000"], "requires a loopback Phrase Gym URL"),
        (["--once", "install"], "--once applies only to Coach running in this terminal"),
        (["--once", "uninstall"], "--once applies only to Coach running in this terminal"),
    ],
)
def test_service_commands_refuse_options_that_cannot_work(monkeypatch, capsys, arguments, message):
    monkeypatch.setattr(coach_cli, "install_coach_service", lambda *args: pytest.fail("install"))
    monkeypatch.setattr(coach_cli, "uninstall_coach_service", lambda: pytest.fail("uninstall"))
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", *arguments])
    with pytest.raises(SystemExit) as error:
        coach_cli.main()
    assert error.value.code == 2
    assert message in capsys.readouterr().err


def test_uninstall_prints_its_report(monkeypatch, capsys):
    monkeypatch.setattr(coach_cli, "uninstall_coach_service", lambda: "removed")
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", "uninstall"])
    coach_cli.main()
    assert capsys.readouterr().out == "removed\n"


def test_a_service_failure_exits_with_its_reason(monkeypatch):
    def refuse():
        raise ServiceError("launchctl bootout failed")

    monkeypatch.setattr(coach_cli, "uninstall_coach_service", refuse)
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", "uninstall"])
    with pytest.raises(SystemExit) as error:
        coach_cli.main()
    assert error.value.code == "phrase-gym-coach uninstall: launchctl bootout failed"
