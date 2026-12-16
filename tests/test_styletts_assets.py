import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from phrase_gym.coach import styletts_runtime
from phrase_gym.coach.bounded_process import ProcessResult
from phrase_gym.coach.paths import runtime_python
from phrase_gym.coach.styletts_model import StyleTTSModel
from phrase_gym.coach.styletts_runtime import StyleTTSRuntime
from phrase_gym.coach.voice_download import DownloadError, PinnedFile

MODEL_FILES = {"config.json": b"config", "speech_tokenizer/model.safetensors": b"weights"}


def pinned(content: bytes) -> dict[str, int | str]:
    return {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}


@pytest.fixture
def model(tmp_path: Path) -> StyleTTSModel:
    manifest = tmp_path / "model.json"
    manifest.write_text(
        json.dumps({name: pinned(content) for name, content in MODEL_FILES.items()}),
        encoding="utf-8",
    )
    return StyleTTSModel(tmp_path / "model", manifest)


def test_model_is_verified_and_only_activated_when_complete(model: StyleTTSModel) -> None:
    fetched: list[str] = []

    def download(file: PinnedFile, destination: Path) -> None:
        assert not model.directory.exists()
        name = file.url.split("/resolve/", 1)[1].split("/", 1)[1]
        fetched.append(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(MODEL_FILES[name])

    model.fetch = download
    assert model.provide() == model.directory
    assert model.provide() == model.directory
    assert fetched == list(MODEL_FILES)
    assert not list(model.directory.parent.glob(".styletts-*"))


def test_model_download_failure_leaves_no_partial_cache(model: StyleTTSModel) -> None:
    def failed_download(_file: PinnedFile, destination: Path) -> None:
        destination.write_bytes(b"unfinished")
        raise DownloadError("download dropped")

    model.fetch = failed_download
    with pytest.raises(DownloadError, match="download dropped"):
        model.provide()
    assert not model.directory.exists()
    assert not list(model.directory.parent.glob(".styletts-*"))


@pytest.mark.parametrize("corruption", ["same size", "truncated", "additional weights", "symlink"])
def test_unverified_cached_weights_are_rejected_without_loading(
    model: StyleTTSModel, corruption: str
) -> None:
    for name, data in MODEL_FILES.items():
        path = model.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    config = model.directory / "config.json"
    if corruption == "same size":
        config.write_bytes(b"tamper")
    elif corruption == "truncated":
        config.write_bytes(b"confi")
    elif corruption == "additional weights":
        (model.directory / "other.safetensors").touch()
    else:
        external = model.directory.parent / "symlinked.json"
        config.rename(external)
        config.symlink_to(external)
    with pytest.raises(RuntimeError, match="model files failed verification"):
        model.provide()


@pytest.fixture
def runtime(tmp_path: Path) -> StyleTTSRuntime:
    manifest = tmp_path / "runtime.json"
    manifest.write_text(
        json.dumps(
            {
                "torch": {
                    "version": "2.15.0",
                    "url": "https://example.test/torch.whl",
                    **pinned(b"wheel"),
                },
            }
        ),
        encoding="utf-8",
    )

    def copy(file: PinnedFile, destination: Path) -> None:
        assert file.size == 5
        destination.write_bytes(b"wheel")

    return StyleTTSRuntime(tmp_path / "runtime", manifest, copy)


def test_install_verifies_before_activation_and_then_reuses_the_runtime(
    runtime: StyleTTSRuntime, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands = []

    async def launch(executable: Path, args: list[str], *, cwd: Path, **_kwargs) -> ProcessResult:
        commands.append(args)
        if "venv" in args:
            binary = runtime_python(Path(args[-1]))
            binary.parent.mkdir(parents=True)
            binary.touch()
        if "install" in args:
            assert "--no-index" in args and "--no-deps" in args
            assert Path(args[-1]).read_bytes() == b"wheel"
        if "-c" in args:
            assert json.loads(args[-1]) == {"torch": "2.15.0"}
            assert executable.is_file()
            assert cwd == executable.parent.parent
        return ProcessResult(0, b"", b"")

    monkeypatch.setattr(styletts_runtime, "run_bounded", launch)
    assert asyncio.run(runtime.provide()) == runtime_python(runtime.directory)
    assert len(commands) == 4
    assert "check" in commands[2] and "-c" in commands[3]
    assert asyncio.run(runtime.provide()) == runtime_python(runtime.directory)
    assert len(commands) == 5 and "-c" in commands[4]


@pytest.mark.parametrize("cached", [False, True])
def test_a_wrong_runtime_cannot_activate(
    runtime: StyleTTSRuntime, monkeypatch: pytest.MonkeyPatch, cached: bool
) -> None:
    if cached:
        runtime.directory.mkdir()

    async def launch(_executable: Path, args: list[str], **_kwargs) -> ProcessResult:
        return ProcessResult(int("-c" in args), b"", b"")

    monkeypatch.setattr(styletts_runtime, "run_bounded", launch)
    with pytest.raises(RuntimeError, match="runtime verification failed"):
        asyncio.run(runtime.provide())
    assert runtime.directory.exists() == cached
    assert not list(runtime.directory.parent.glob(".styletts-runtime-*"))


@pytest.mark.parametrize("kind", ["corrupt", "timeout", "failed"])
def test_runtime_failure_does_not_activate_and_retry_can_recover(runtime, monkeypatch, kind):
    original = runtime.fetch
    if kind == "corrupt":
        runtime.fetch = lambda _pin, path: path.write_bytes(b"wrong")

    async def fail(*args, **kwargs):
        if kind == "timeout":
            raise TimeoutError
        return ProcessResult(1, b"", b"installer failed")

    monkeypatch.setattr(styletts_runtime, "run_bounded", fail)
    with pytest.raises(RuntimeError):
        asyncio.run(runtime.provide())
    assert not runtime.directory.exists()
    assert not list(runtime.directory.parent.glob(".styletts-runtime-*"))
    runtime.fetch = original

    async def succeed(_executable, args, **kwargs):
        if "venv" in args:
            executable = runtime_python(Path(args[-1]))
            executable.parent.mkdir(parents=True)
            executable.touch()
        return ProcessResult(0, b"", b"")

    monkeypatch.setattr(styletts_runtime, "run_bounded", succeed)
    assert asyncio.run(runtime.provide()).is_file()
