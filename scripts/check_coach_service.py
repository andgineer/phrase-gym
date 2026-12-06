"""Install, kill and uninstall the real per-user Coach service on this machine."""

import argparse
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

from phrase_gym.deploy.coach_service import service_log, service_manager
from phrase_gym.deploy.launchd import LABEL
from phrase_gym.deploy.systemd import UNIT
from phrase_gym.deploy.windows_task import TASK

WAIT_SECONDS = 60


def windows_coach_pid() -> int | None:
    # The host's child is the phrase-gym-coach launcher; there is no service manager to ask.
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-CimInstance Win32_Process -Filter \"Name='phrase-gym-coach.exe'\" "
            "| Select-Object -ExpandProperty ProcessId",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    pids = [int(line) for line in result.stdout.split() if line.isdigit()]
    return pids[0] if pids else None


def current_pid() -> int | None:
    if sys.platform == "win32":
        return windows_coach_pid()
    if sys.platform == "darwin":
        result = subprocess.run(
            ["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"],
            capture_output=True,
            text=True,
            check=False,
        )
        found = re.search(r"^\s*pid = (\d+)$", result.stdout, re.MULTILINE)
        return int(found.group(1)) if result.returncode == 0 and found else None
    result = subprocess.run(
        ["systemctl", "--user", "show", "--property=MainPID", "--value", UNIT],
        capture_output=True,
        text=True,
        check=False,
    )
    pid = result.stdout.strip()
    return int(pid) if result.returncode == 0 and pid.isdigit() and int(pid) else None


def registered() -> bool:
    if sys.platform == "win32":
        command = ["schtasks", "/Query", "/TN", TASK]
    elif sys.platform == "darwin":
        command = ["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"]
    else:
        command = ["systemctl", "--user", "is-enabled", UNIT]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0


def wait_for_pid(other_than: int | None = None) -> int:
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        pid = current_pid()
        if pid and pid != other_than:
            return pid
        time.sleep(0.5)
    raise SystemExit(f"Coach did not run within {WAIT_SECONDS} s")


def starts(log: Path) -> int:
    if not log.exists():
        return 0
    return log.read_text(encoding="utf-8", errors="replace").count("Coach is waiting for work")


def wait_for_starts(log: Path, count: int) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while starts(log) < count:
        if time.monotonic() > deadline:
            raise SystemExit(f"{log} did not record Coach start {count} within {WAIT_SECONDS} s")
        time.sleep(0.5)


def kill(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], check=True)
    else:
        os.kill(pid, signal.SIGKILL)


def wait_until_stopped() -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while current_pid() is not None:
        if time.monotonic() > deadline:
            raise SystemExit(f"Coach still runs {WAIT_SECONDS} s after uninstall")
        time.sleep(0.5)


def coach(command: Path, *arguments: str) -> None:
    result = subprocess.run([str(command), *arguments], capture_output=True, text=True, check=False)
    print(f"$ phrase-gym-coach {' '.join(arguments)}\n{result.stdout}{result.stderr}", flush=True)
    if result.returncode:
        raise SystemExit(f"phrase-gym-coach {arguments[0]} exited with {result.returncode}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--command", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8799")
    args = parser.parse_args()
    unit_file = service_manager().path
    log = service_log()
    before = starts(log)
    try:
        coach(args.command, "install", "--url", args.url)
        first = wait_for_pid()
        wait_for_starts(log, before + 1)
        print(f"Coach runs as pid {first} and is waiting for work; killing it.", flush=True)
        kill(first)
        second = wait_for_pid(other_than=first)
        wait_for_starts(log, before + 2)
        print(f"The service manager restarted Coach as pid {second}.", flush=True)
    finally:
        coach(args.command, "uninstall")
    if registered() or unit_file.exists():
        raise SystemExit(f"The service is still registered or {unit_file} remains")
    wait_until_stopped()
    print(f"Registration and {unit_file} are gone, and Coach no longer runs.", flush=True)
    print(f"{log} recorded both Coach starts:", flush=True)
    print(log.read_text(encoding="utf-8"), flush=True)


if __name__ == "__main__":
    main()
