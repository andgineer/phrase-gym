import os
import shutil
import sys
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

from phrase_gym.coach.bounded_process import OutputLimitError, ProcessResult, run_bounded

PIPER_VERSION = "1.8.0"
PACKAGES = (
    f"piper-tts=={PIPER_VERSION}",
    "onnxruntime==1.31.0",
    "flatbuffers==25.12.19",
    "numpy==2.5.4",
    "packaging==25.0",
    "pathvalidate==3.3.1",
    "protobuf==7.36.2",
)
VENV_TIMEOUT = 300.0
INSTALL_TIMEOUT = 900.0
OUTPUT_LIMIT = 1024 * 1024
# espeak-ng truncates its data path at 160 bytes, and Piper keeps that data inside the package.
ESPEAK_PATH_LIMIT = 159

Runner = Callable[[Path, list[str], Path, float], Awaitable[ProcessResult]]


class RuntimeInstallError(RuntimeError):
    pass


def runtime_python(root: Path) -> Path:
    return root / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def espeak_data(root: Path) -> Path:
    if sys.platform == "win32":
        return root / "Lib/site-packages/piper/espeak-ng-data"
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return root / "lib" / version / "site-packages/piper/espeak-ng-data"


async def run_step(program: Path, arguments: list[str], cwd: Path, timeout: float) -> ProcessResult:
    # The learner's proxy, certificate and index settings reach venv and pip unchanged.
    return await run_bounded(
        program,
        arguments,
        cwd=cwd,
        environment=dict(os.environ),
        timeout=timeout,
        stdout_limit=OUTPUT_LIMIT,
        stderr_limit=OUTPUT_LIMIT,
    )


async def _step(
    run: Runner,
    program: Path,
    arguments: list[str],
    cwd: Path,
    timeout: float,
) -> None:
    try:
        result = await run(program, arguments, cwd, timeout)
    except (TimeoutError, OutputLimitError, OSError) as error:
        raise RuntimeInstallError(f"Installing the Piper runtime failed: {error}") from error
    if result.returncode:
        detail = (result.stderr or result.stdout).decode(errors="replace").strip()[-400:]
        raise RuntimeInstallError(f"Installing the Piper runtime failed: {detail}")


async def install_runtime(
    target: Path,
    base_python: Path = Path(sys.executable),
    run: Runner = run_step,
) -> Path:
    """Builds the pinned environment in a sibling folder and renames it into place when whole."""
    if len(os.fsencode(espeak_data(target))) > ESPEAK_PATH_LIMIT:
        raise RuntimeInstallError(
            f"The Piper runtime folder {target} is too long for Piper's espeak-ng; "
            "set up Piper by hand in a shorter folder (see the Coach voices guide)",
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(dir=target.parent, prefix=f".{target.name}-"))
    try:
        await _step(
            run,
            base_python,
            ["-I", "-m", "venv", str(staging)],
            target.parent,
            VENV_TIMEOUT,
        )
        python = runtime_python(staging)
        pip = [
            "-I",
            "-m",
            "pip",
            "--disable-pip-version-check",
            "--no-input",
        ]
        install = [*pip, "install", "--no-deps", "--only-binary=:all:", *PACKAGES]
        await _step(run, python, install, staging, INSTALL_TIMEOUT)
        await _step(run, python, [*pip, "check"], staging, VENV_TIMEOUT)
        staging.rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return runtime_python(target)
