import json
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path

import pytest

from phrase_gym.deploy.service import Service, ServiceError
from phrase_gym.deploy.windows_host import RESTART_SECONDS, supervise
from phrase_gym.deploy.windows_task import TASK, ScheduledTask
from tests.executables import python_program

NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


class Schtasks:
    """Records schtasks calls; the task exists after /Create until /Delete."""

    def __init__(self, registered: bool = False, failing: str = ""):
        self.calls: list[list[str]] = []
        self.registered = registered
        self.failing = failing

    def __call__(self, command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(command))
        verb = command[1]
        code = 0
        if verb == self.failing:
            code = 1
        elif verb == "/Create":
            self.registered = True
        elif verb == "/Delete":
            self.registered = False
        elif verb in ("/Query", "/End"):
            code = 0 if self.registered else 1
        return subprocess.CompletedProcess(command, code, "", "ERROR: denied" if code else "")

    def verbs(self) -> list[str]:
        return [call[1] for call in self.calls]


def service(tmp_path: Path) -> Service:
    return Service(
        description="Phrase Gym Coach",
        program=(r"C:\Tools\phrase-gym-coach.exe", "--url", "http://127.0.0.1:8000"),
        environment={"PATH": r"C:\Tools;C:\Windows", "PHRASE_GYM_COACH_WORKSPACE": "W & <x>"},
        log=tmp_path / "logs" / "coach-service.log",
    )


def task(tmp_path: Path, schtasks: Schtasks) -> ScheduledTask:
    pythonw = tmp_path / "venv" / "Scripts" / "pythonw.exe"
    pythonw.parent.mkdir(parents=True, exist_ok=True)
    pythonw.write_bytes(b"MZ")
    return ScheduledTask(tmp_path / "coach", r"LAPTOP\learner", pythonw, schtasks)


def test_install_registers_a_windowless_logon_task_for_this_user_and_starts_it(tmp_path):
    schtasks = Schtasks()
    scheduled = task(tmp_path, schtasks)
    path = scheduled.install(service(tmp_path))
    assert schtasks.calls[-2:] == [
        ["schtasks", "/Create", "/TN", TASK, "/XML", str(path), "/F"],
        ["schtasks", "/Run", "/TN", TASK],
    ]
    root = ET.fromstring(path.read_text(encoding="utf-16"))  # noqa: S314
    assert root.findtext("t:Triggers/t:LogonTrigger/t:UserId", namespaces=NS) == r"LAPTOP\learner"
    principal = root.find("t:Principals/t:Principal", NS)
    assert principal is not None
    assert principal.findtext("t:LogonType", namespaces=NS) == "InteractiveToken"
    assert principal.findtext("t:RunLevel", namespaces=NS) == "LeastPrivilege"
    assert root.findtext("t:Settings/t:ExecutionTimeLimit", namespaces=NS) == "PT0S"
    action = root.find("t:Actions/t:Exec", NS)
    assert action is not None
    assert action.findtext("t:Command", namespaces=NS) == str(scheduled.pythonw)
    config = tmp_path / "coach" / "coach-service.json"
    assert action.findtext("t:Arguments", namespaces=NS) == subprocess.list2cmdline(
        ["-m", "phrase_gym.deploy.windows_host", str(config)]
    )
    assert json.loads(config.read_text(encoding="utf-8")) == {
        "program": list(service(tmp_path).program),
        "environment": dict(service(tmp_path).environment),
        "log": str(tmp_path / "logs" / "coach-service.log"),
    }


def test_reinstall_ends_the_running_task_before_replacing_it(tmp_path):
    schtasks = Schtasks(registered=True)
    task(tmp_path, schtasks).install(service(tmp_path))
    assert schtasks.verbs() == ["/Query", "/End", "/Create", "/Run"]


def test_a_failed_start_leaves_no_registration_or_files(tmp_path):
    schtasks = Schtasks(failing="/Run")
    scheduled = task(tmp_path, schtasks)
    with pytest.raises(ServiceError, match="schtasks /Run /TN Phrase Gym Coach failed"):
        scheduled.install(service(tmp_path))
    assert not schtasks.registered
    assert not scheduled.path.exists()
    assert not scheduled.config.exists()


def test_install_refuses_without_a_windowless_python(tmp_path):
    scheduled = ScheduledTask(tmp_path, "learner", tmp_path / "pythonw.exe", Schtasks())
    with pytest.raises(ServiceError, match="cannot run without a window"):
        scheduled.install(service(tmp_path))


def test_uninstall_ends_and_deletes_the_task_and_its_files(tmp_path):
    schtasks = Schtasks()
    scheduled = task(tmp_path, schtasks)
    scheduled.install(service(tmp_path))
    schtasks.calls.clear()
    assert scheduled.uninstall() == scheduled.path
    assert schtasks.verbs() == ["/Query", "/End", "/Query", "/Delete"]
    assert not scheduled.path.exists()
    assert not scheduled.config.exists()
    schtasks.calls.clear()
    assert scheduled.uninstall() is None
    assert schtasks.verbs() == ["/Query"]


def host_config(tmp_path: Path, program: list[str], environment: dict[str, str]) -> Path:
    config = tmp_path / "coach-service.json"
    log = tmp_path / "logs" / "coach-service.log"
    config.write_text(
        json.dumps({"program": program, "environment": environment, "log": str(log)}),
        encoding="utf-8",
    )
    return config


def test_the_host_restarts_coach_after_every_exit_and_logs_it(tmp_path):
    program = python_program(
        tmp_path / "coach",
        "import os, sys\n"
        "print('Coach is waiting for work', os.environ['CHOSEN'], os.environ['PYTHONUTF8'])\n"
        "sys.exit(3)\n",
    )
    pauses: list[float] = []
    config = host_config(tmp_path, [str(program)], {"CHOSEN": "“chosen”"})
    supervise(config, starts=2, sleep=pauses.append)
    log = (tmp_path / "logs" / "coach-service.log").read_text(encoding="utf-8").splitlines()
    assert [line for line in log if "waiting" in line] == [
        "Coach is waiting for work “chosen” 1"
    ] * 2
    assert sum("Coach exited with code 3; restarting in 5 s" in line for line in log) == 2
    assert pauses == [RESTART_SECONDS, RESTART_SECONDS]


def test_the_host_keeps_retrying_a_coach_that_cannot_start(tmp_path):
    pauses: list[float] = []
    config = host_config(tmp_path, [str(tmp_path / "missing-coach")], {})
    supervise(config, starts=2, sleep=pauses.append)
    log = (tmp_path / "logs" / "coach-service.log").read_text(encoding="utf-8")
    assert log.count("Coach could not start") == 2
    assert pauses == [RESTART_SECONDS, RESTART_SECONDS]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")
def test_ending_the_host_ends_coach(tmp_path):
    marker = tmp_path / "coach.pid"
    program = python_program(
        tmp_path / "coach",
        "import os, pathlib, sys, time\n"
        f"pathlib.Path({str(marker)!r}).write_text(str(os.getpid()))\n"
        "time.sleep(60)\n",
    )
    config = host_config(tmp_path, [str(program)], {})
    host = subprocess.Popen([sys.executable, "-m", "phrase_gym.deploy.windows_host", str(config)])
    try:
        for _ in range(300):
            if marker.exists() and marker.read_text(encoding="utf-8"):
                break
            time.sleep(0.1)
        coach = int(marker.read_text(encoding="utf-8"))
    finally:
        host.kill()
        host.wait()
    listed = ""
    for _ in range(50):
        listed = subprocess.run(
            ["tasklist", "/FI", f"PID eq {coach}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        if str(coach) not in listed:
            break
        time.sleep(0.1)
    assert str(coach) not in listed
