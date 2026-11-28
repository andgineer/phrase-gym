import shutil
import subprocess
from pathlib import Path

# CreateProcess accepts at most 32,767 UTF-16 units; the margin stays clear of that hard limit.
WINDOWS_COMMAND_UNITS = 30_000
# Linux caps a single argument at 128 KiB (MAX_ARG_STRLEN).
POSIX_PROMPT_BYTES = 100 * 1024
FILE_TASK = "Read your task from {} and execute it."
DIRECT = "argument"


def _utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


# An npm .cmd/.bat shim runs through cmd.exe, which caps the line at 8,191 characters and
# reinterprets %, ^, &, quotes and newlines; only a native executable takes the prompt verbatim.
def _native_windows_executable(command_head: str) -> bool:
    resolved = shutil.which(command_head)
    return resolved is not None and Path(resolved).suffix.lower() == ".exe"


def with_prompt(
    run_args: str | list[str],
    command_head: str,
    prompt: str,
    prompt_file: Path,
) -> tuple[str | list[str], str]:
    file_task = FILE_TASK.format(prompt_file.as_posix())
    if isinstance(run_args, list):
        if len(prompt.encode()) <= POSIX_PROMPT_BYTES:
            return [*run_args, prompt], DIRECT
        return [*run_args, file_task], "file: prompt over 100 KiB"
    fallback = f"{run_args} {subprocess.list2cmdline([file_task])}"
    if not _native_windows_executable(command_head):
        return fallback, "file: not a native .exe"
    direct = f"{run_args} {subprocess.list2cmdline([prompt])}"
    if _utf16_units(direct) > WINDOWS_COMMAND_UNITS:
        return fallback, "file: command line over 30,000 UTF-16 units"
    return direct, DIRECT
