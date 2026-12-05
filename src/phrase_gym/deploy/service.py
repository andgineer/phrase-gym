import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


class ServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class Service:
    description: str
    program: tuple[str, ...]
    environment: Mapping[str, str]
    log: Path


def run_command(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(list(command), capture_output=True, text=True, check=False)  # noqa: S603
    except OSError as error:
        raise ServiceError(f"{command[0]} is not available: {error}") from error


def checked(result: subprocess.CompletedProcess[str]) -> None:
    if result.returncode:
        output = (result.stderr or result.stdout or "").strip()
        command = " ".join(result.args)
        raise ServiceError(f"{command} failed with exit code {result.returncode}: {output}")
