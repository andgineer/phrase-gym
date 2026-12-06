"""Keeps Coach running for the Windows logon task, as launchd KeepAlive and systemd Restart do.

Task Scheduler restarts only a task that fails to start, never one whose program exits, and it
cannot redirect output, so this host restarts Coach and writes its log.
"""

import json
import os
import subprocess
import sys
import time
import traceback
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import IO

RESTART_SECONDS = 5.0

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _KILL_ON_JOB_CLOSE = 0x2000
    _EXTENDED_LIMIT_INFORMATION = 9

    class _BasicLimits(ctypes.Structure):
        _fields_ = (
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        )

    class _ExtendedLimits(ctypes.Structure):
        _fields_ = (
            ("BasicLimitInformation", _BasicLimits),
            ("IoInfo", ctypes.c_ulonglong * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    _kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    def _bind_to_host(process: subprocess.Popen[bytes]) -> Callable[[], None]:
        """Ending the task kills only this host; the job then ends Coach and its CLI calls."""
        job = _kernel32.CreateJobObjectW(None, None)
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        _kernel32.SetInformationJobObject(
            job,
            _EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(limits),
            ctypes.sizeof(limits),
        )
        _kernel32.AssignProcessToJobObject(job, int(process._handle))  # noqa: SLF001
        return lambda: _kernel32.CloseHandle(job)

    _NO_WINDOW = subprocess.CREATE_NO_WINDOW
else:

    def _bind_to_host(_process: subprocess.Popen[bytes]) -> Callable[[], None]:
        return lambda: None

    _NO_WINDOW = 0


def note(log: IO[str], message: str) -> None:
    log.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} {message}\n")
    log.flush()


def coach_environment(environment: Mapping[str, str]) -> dict[str, str]:
    # A log file is not a console, so Python would otherwise buffer it and write the ANSI code page.
    return {**os.environ, **environment, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}


def supervise(
    config: Path,
    starts: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    settings = json.loads(config.read_text(encoding="utf-8"))
    log_path = Path(settings["log"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = 0
    with log_path.open("a", encoding="utf-8") as log:
        while starts is None or started < starts:
            started += 1
            try:
                process = subprocess.Popen(  # noqa: S603
                    settings["program"],
                    env=coach_environment(settings["environment"]),
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=_NO_WINDOW,
                )
            except OSError as error:
                note(log, f"Coach could not start: {error}; retrying in {RESTART_SECONDS:g} s")
            else:
                release = _bind_to_host(process)
                code = process.wait()
                release()
                note(log, f"Coach exited with code {code}; restarting in {RESTART_SECONDS:g} s")
            sleep(RESTART_SECONDS)


def main() -> None:
    config = Path(sys.argv[1])
    try:
        supervise(config)
    except Exception:
        # pythonw has no console, so the log is the only place a host failure can show.
        settings = json.loads(config.read_text(encoding="utf-8"))
        with Path(settings["log"]).open("a", encoding="utf-8") as log:
            note(log, f"Coach's Windows host failed:\n{traceback.format_exc()}")
        raise


if __name__ == "__main__":
    main()
