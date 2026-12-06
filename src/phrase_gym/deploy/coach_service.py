import os
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from phrase_gym.coach.paths import WORKSPACE_ENV, coach_data_dir, coach_workspace
from phrase_gym.deploy.launchd import LaunchAgent
from phrase_gym.deploy.service import Runner, Service, ServiceError, run_command
from phrase_gym.deploy.systemd import UserUnit
from phrase_gym.deploy.windows_task import ScheduledTask
from phrase_gym.installation import source_checkout

COMMAND = "phrase-gym-coach"


class ServiceManager(Protocol):
    path: Path

    def install(self, service: Service) -> Path: ...

    def uninstall(self) -> Path | None: ...


def coach_executable(argv0: str | None = None, python: str | None = None) -> Path:
    candidates = (Path(argv0 or sys.argv[0]), Path(python or sys.executable).parent / COMMAND)
    for candidate in candidates:
        # Windows launchers are phrase-gym-coach.exe, while sys.argv[0] may omit the suffix.
        for path in (candidate, candidate.with_name(f"{candidate.name}.exe")):
            if path.name.lower() in (COMMAND, f"{COMMAND}.exe") and path.is_file():
                return path.absolute()
    raise ServiceError(f"Run install from the installed {COMMAND} command.")


def service_log() -> Path:
    # Service managers never create the log folder, so it must not live in a clearable cache.
    folder = coach_workspace() if os.environ.get(WORKSPACE_ENV) else coach_data_dir()
    return folder.absolute() / "logs" / "coach-service.log"


def coach_service(url: str, cli: str | None, executable: Path) -> Service:
    """The service keeps only PATH and the workspace override, never tokens or other secrets."""
    environment = {"PATH": os.environ.get("PATH") or os.defpath}
    if os.environ.get(WORKSPACE_ENV):
        environment[WORKSPACE_ENV] = str(coach_workspace().absolute())
    return Service(
        description="Phrase Gym Coach",
        program=(str(executable), "--url", url, *(("--cli", cli) if cli else ())),
        environment=environment,
        log=service_log(),
    )


def service_manager(
    platform: str | None = None,
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
    run: Runner = run_command,
    sleep: Callable[[float], None] = time.sleep,
) -> ServiceManager:
    platform = platform or sys.platform
    home = home or Path.home()
    environ = os.environ if environ is None else environ
    if platform == "darwin":
        return LaunchAgent(home / "Library" / "LaunchAgents", os.getuid(), run, sleep)
    if platform.startswith("linux"):
        config_home = Path(environ.get("XDG_CONFIG_HOME") or home / ".config")
        return UserUnit(config_home, run)
    if platform == "win32":
        user = f"{environ.get('USERDOMAIN', '')}\\{environ.get('USERNAME', '')}".lstrip("\\")
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        return ScheduledTask(service_log().parent.parent, user, pythonw, run)
    raise ServiceError(
        f"Coach's background service needs macOS launchd, Linux systemd or Windows Task "
        f"Scheduler; on {platform}, keep {COMMAND} running in a terminal instead.",
    )


def install_coach_service(
    url: str,
    cli: str | None,
    manager: ServiceManager | None = None,
) -> str:
    manager = manager or service_manager()
    service = coach_service(url, cli, coach_executable())
    service.log.parent.mkdir(parents=True, exist_ok=True)
    path = manager.install(service)
    checkout = source_checkout()
    origin = (
        [f"Source checkout: {checkout}; the service runs the code checked out there."]
        if checkout
        else []
    )
    return "\n".join(
        [
            "Coach now runs in the background and starts again after a restart or a crash.",
            f"Service file: {path}",
            f"Runs: {service.program[0]}",
            *origin,
            f"Log: {service.log}",
            "It uses this terminal's PATH; install again after installing or moving a CLI.",
            f"Remove it with: {COMMAND} uninstall",
        ],
    )


def uninstall_coach_service(manager: ServiceManager | None = None) -> str:
    path = (manager or service_manager()).uninstall()
    if path is None:
        return "No Coach background service is installed; nothing to remove."
    return (
        f"Removed Coach's background service ({path}). "
        "Coach's voices, attempts and logs and Phrase Gym's data stay in place."
    )
