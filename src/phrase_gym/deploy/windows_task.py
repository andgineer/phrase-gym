import json
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

from phrase_gym.deploy.service import Runner, Service, ServiceError, checked

TASK = "Phrase Gym Coach"
HOST_MODULE = "phrase_gym.deploy.windows_host"


def task_xml(service: Service, user: str, pythonw: Path, config: Path) -> str:
    arguments = subprocess.list2cmdline(["-m", HOST_MODULE, str(config)])
    # A logon trigger and interactive token for this user only need no administrator rights.
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>{escape(service.description)}</Description></RegistrationInfo>
  <Triggers>
    <LogonTrigger><Enabled>true</Enabled><UserId>{escape(user)}</UserId></LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{escape(user)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(pythonw))}</Command>
      <Arguments>{escape(arguments)}</Arguments>
    </Exec>
  </Actions>
</Task>
"""


class ScheduledTask:
    """A per-user Task Scheduler task that starts Coach's host at logon and on install."""

    def __init__(self, folder: Path, user: str, pythonw: Path, run: Runner):
        self.path = folder / "coach-service.xml"
        self.config = folder / "coach-service.json"
        self.user = user
        self.pythonw = pythonw
        self.run = run

    def schtasks(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return self.run(["schtasks", *arguments])

    def registered(self) -> bool:
        return self.schtasks("/Query", "/TN", TASK).returncode == 0

    def stop(self) -> None:
        if self.registered():
            # Ending the host closes its job, which ends Coach; a stopped task reports an error.
            self.schtasks("/End", "/TN", TASK)

    def install(self, service: Service) -> Path:
        if not self.pythonw.is_file():
            raise ServiceError(f"{self.pythonw} is missing, so Coach cannot run without a window.")
        self.stop()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        settings = {
            "program": list(service.program),
            "environment": dict(service.environment),
            "log": str(service.log),
        }
        self.config.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        self.path.write_text(
            task_xml(service, self.user, self.pythonw, self.config),
            encoding="utf-16",
        )
        try:
            checked(self.schtasks("/Create", "/TN", TASK, "/XML", str(self.path), "/F"))
            checked(self.schtasks("/Run", "/TN", TASK))
        except ServiceError:
            # A leftover registration would still start Coach at the next logon.
            self.schtasks("/Delete", "/TN", TASK, "/F")
            self.path.unlink(missing_ok=True)
            self.config.unlink(missing_ok=True)
            raise
        return self.path

    def uninstall(self) -> Path | None:
        if not self.path.exists() and not self.registered():
            return None
        self.stop()
        if self.registered():
            checked(self.schtasks("/Delete", "/TN", TASK, "/F"))
        self.path.unlink(missing_ok=True)
        self.config.unlink(missing_ok=True)
        return self.path
