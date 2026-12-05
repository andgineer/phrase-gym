import plistlib
from collections.abc import Callable
from pathlib import Path

from phrase_gym.deploy.service import Runner, Service, ServiceError, checked

LABEL = "io.github.andgineer.phrase-gym-coach"
STOP_CHECKS = 100
STOP_INTERVAL = 0.1


def plist_content(service: Service) -> bytes:
    return plistlib.dumps(
        {
            "Label": LABEL,
            "ProgramArguments": list(service.program),
            "EnvironmentVariables": dict(service.environment),
            "RunAtLoad": True,
            "KeepAlive": True,
            "StandardOutPath": str(service.log),
            "StandardErrorPath": str(service.log),
        },
    )


class LaunchAgent:
    def __init__(self, folder: Path, uid: int, run: Runner, sleep: Callable[[float], None]):
        self.path = folder / f"{LABEL}.plist"
        self.domain = f"gui/{uid}"
        self.target = f"{self.domain}/{LABEL}"
        self.run = run
        self.sleep = sleep

    def loaded(self) -> bool:
        return self.run(["launchctl", "print", self.target]).returncode == 0

    def stop(self) -> None:
        if not self.loaded():
            return
        result = self.run(["launchctl", "bootout", self.target])
        # bootout can report an error while launchd still removes the job, so wait on the outcome.
        for _ in range(STOP_CHECKS):
            if not self.loaded():
                return
            self.sleep(STOP_INTERVAL)
        checked(result)
        raise ServiceError(f"launchd still runs {self.target} after launchctl bootout")

    def install(self, service: Service) -> Path:
        self.stop()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(plist_content(service))
        try:
            checked(self.run(["launchctl", "enable", self.target]))
            checked(self.run(["launchctl", "bootstrap", self.domain, str(self.path)]))
        except ServiceError:
            # A leftover plist would still start Coach at the next login.
            self.path.unlink(missing_ok=True)
            raise
        return self.path

    def uninstall(self) -> Path | None:
        if not self.path.exists() and not self.loaded():
            return None
        self.stop()
        self.path.unlink(missing_ok=True)
        return self.path
