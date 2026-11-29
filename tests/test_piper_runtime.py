import asyncio
from pathlib import Path

import pytest

from phrase_gym.coach import piper_runtime
from phrase_gym.coach.bounded_process import ProcessResult
from phrase_gym.coach.piper_runtime import (
    PACKAGES,
    RuntimeInstallError,
    install_runtime,
    runtime_python,
)

BASE = Path("/opt/python3.13")


@pytest.fixture(autouse=True)
def roomy_espeak_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(piper_runtime, "ESPEAK_PATH_LIMIT", 4_096)


class FakeRunner:
    def __init__(self, fail_on: str | None = None, error: BaseException | None = None):
        self.calls: list[tuple[Path, list[str]]] = []
        self.fail_on = fail_on
        self.error = error

    async def __call__(
        self, program: Path, arguments: list[str], _cwd: Path, _timeout: float
    ) -> ProcessResult:
        self.calls.append((program, arguments))
        if self.fail_on in arguments:
            if self.error:
                raise self.error
            return ProcessResult(1, b"", b"ERROR: No matching distribution for onnxruntime")
        if arguments[2] == "venv":
            python = runtime_python(Path(arguments[3]))
            python.parent.mkdir(parents=True)
            python.write_text("")
        return ProcessResult(0, b"", b"")


def install(target: Path, runner: FakeRunner) -> Path:
    return asyncio.run(install_runtime(target, BASE, runner))


def test_the_pinned_runtime_is_built_aside_and_renamed_into_place(tmp_path: Path) -> None:
    runner = FakeRunner()
    target = tmp_path / "piper-1.8.0"
    assert install(target, runner) == runtime_python(target)
    assert runtime_python(target).is_file()
    assert [path.name for path in tmp_path.iterdir()] == ["piper-1.8.0"]
    (venv, venv_args), (python, install_args), (_, check_args) = runner.calls
    assert venv == BASE
    assert venv_args[:3] == ["-I", "-m", "venv"]
    assert python == runtime_python(Path(venv_args[3]))
    assert install_args[-len(PACKAGES) - 3 :] == [
        "install",
        "--no-deps",
        "--only-binary=:all:",
        *PACKAGES,
    ]
    assert "piper-tts==1.8.0" in PACKAGES
    assert check_args[-1] == "check"


@pytest.mark.parametrize(
    ("fail_on", "error", "message"),
    [
        ("install", None, "No matching distribution"),
        ("check", TimeoutError("slow"), "slow"),
    ],
)
def test_a_failed_install_leaves_nothing_behind(
    tmp_path: Path, fail_on: str, error: BaseException | None, message: str
) -> None:
    target = tmp_path / "piper-1.8.0"
    with pytest.raises(RuntimeInstallError, match=message):
        install(target, FakeRunner(fail_on, error))
    assert list(tmp_path.iterdir()) == []


def test_a_runtime_folder_too_long_for_espeak_is_refused_before_installing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(piper_runtime, "ESPEAK_PATH_LIMIT", 159)
    runner = FakeRunner()
    target = Path("/Users") / ("x" * 80) / "Library/Application Support/piper-1.8.0"
    with pytest.raises(RuntimeInstallError, match="too long for Piper's espeak-ng"):
        install(target, runner)
    assert runner.calls == []
