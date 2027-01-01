import asyncio
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType

import pytest

from phrase_gym.coach import qwen_runtime, speech_platform, styletts_runtime, voice_model
from phrase_gym.coach.bounded_process import ProcessResult
from phrase_gym.coach.paths import runtime_python
from phrase_gym.coach.qwen_model import QWEN_MODEL
from phrase_gym.coach.qwen_runtime import QwenRuntime
from phrase_gym.coach.styletts_model import STYLETTS_MODEL
from phrase_gym.coach.styletts_runtime import StyleTTSRuntime
from phrase_gym.coach.voice_download import DownloadError, PinnedFile
from phrase_gym.coach.voice_model import VoiceModel

MODEL_FILES = {"config.json": b"config", "speech_tokenizer/model.safetensors": b"weights"}


@dataclass(frozen=True)
class RuntimeCase:
    runtime: Callable[..., QwenRuntime | StyleTTSRuntime]
    module: ModuleType
    package: str
    version: str
    prefix: str
    unverified: str


QWEN = RuntimeCase(
    QwenRuntime,
    qwen_runtime,
    "mlx_audio",
    "0.5.9",
    ".qwen-runtime-",
    "could not verify its MLX speech runtime",
)
STYLETTS = RuntimeCase(
    StyleTTSRuntime,
    styletts_runtime,
    "torch",
    "2.15.0",
    ".styletts-runtime-",
    "runtime verification failed",
)
each_runtime = pytest.mark.parametrize("case", [QWEN, STYLETTS], ids=["qwen", "styletts"])


def pinned(content: bytes) -> dict[str, int | str]:
    return {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}


@pytest.fixture(params=[QWEN_MODEL, STYLETTS_MODEL], ids=["qwen", "styletts"])
def model(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> VoiceModel:
    monkeypatch.setattr(voice_model, "coach_models_dir", lambda: tmp_path / "models")
    manifest = tmp_path / "model.json"
    manifest.write_text(
        json.dumps({name: pinned(content) for name, content in MODEL_FILES.items()}),
        encoding="utf-8",
    )
    return replace(request.param, manifest=manifest)


def leftovers(model: VoiceModel) -> list[Path]:
    return [path for path in model.directory.parent.iterdir() if path != model.directory]


def test_model_is_verified_and_only_activated_when_complete(model: VoiceModel) -> None:
    fetched: list[str] = []

    def download(file: PinnedFile, destination: Path) -> None:
        assert not model.directory.exists()
        name = file.url.split("/resolve/", 1)[1].split("/", 1)[1]
        fetched.append(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(MODEL_FILES[name])

    model = replace(model, fetch=download)
    assert model.provide() == model.directory
    assert model.provide() == model.directory
    assert fetched == list(MODEL_FILES)
    assert not leftovers(model)


def test_model_download_failure_leaves_no_partial_cache(model: VoiceModel) -> None:
    def failed_download(_file: PinnedFile, destination: Path) -> None:
        destination.write_bytes(b"unfinished")
        raise DownloadError("download dropped")

    with pytest.raises(DownloadError, match="download dropped"):
        replace(model, fetch=failed_download).provide()
    assert not model.directory.exists()
    assert not leftovers(model)


@pytest.mark.parametrize(
    "corruption", ["same size", "truncated", "additional weights", "symlink", "symlinked folder"]
)
def test_unverified_cached_weights_are_rejected_without_loading(
    model: VoiceModel, corruption: str
) -> None:
    for name, data in MODEL_FILES.items():
        path = model.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    config = model.directory / "config.json"
    external = model.directory.parent / "elsewhere"
    if corruption == "same size":
        config.write_bytes(b"tamper")
    elif corruption == "truncated":
        config.write_bytes(b"confi")
    elif corruption == "additional weights":
        (model.directory / "other.safetensors").touch()
    elif corruption == "symlink":
        config.rename(external)
        config.symlink_to(external)
    else:
        model.directory.rename(external)
        model.directory.symlink_to(external, target_is_directory=True)
    with pytest.raises(RuntimeError, match=f"{model.name} model files failed verification"):
        model.provide()


def installable(case: RuntimeCase, tmp_path: Path) -> QwenRuntime | StyleTTSRuntime:
    manifest = tmp_path / "runtime.json"
    wheel = {"version": case.version, "url": f"https://example.test/{case.package}.whl"}
    manifest.write_text(json.dumps({case.package: wheel | pinned(b"wheel")}), encoding="utf-8")

    def copy(file: PinnedFile, destination: Path) -> None:
        assert file.size == 5
        destination.write_bytes(b"wheel")

    return case.runtime(tmp_path / "runtime", manifest, copy)


@each_runtime
def test_install_verifies_before_activation_and_then_reuses_the_runtime(
    case: RuntimeCase, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = installable(case, tmp_path)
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
            assert json.loads(args[-1]) == {case.package: case.version}
            assert executable.is_file()
            assert cwd == executable.parent.parent
        return ProcessResult(0, b"", b"")

    monkeypatch.setattr(case.module, "run_bounded", launch)
    assert asyncio.run(runtime.provide()) == runtime_python(runtime.directory)
    assert len(commands) == 4
    assert "check" in commands[2] and "-c" in commands[3]
    assert asyncio.run(runtime.provide()) == runtime_python(runtime.directory)
    assert len(commands) == 5 and "-c" in commands[4]


@each_runtime
@pytest.mark.parametrize("cached", [False, True])
def test_a_wrong_runtime_cannot_activate(
    case: RuntimeCase, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cached: bool
) -> None:
    runtime = installable(case, tmp_path)
    if cached:
        runtime.directory.mkdir()

    async def launch(_executable: Path, args: list[str], **_kwargs) -> ProcessResult:
        return ProcessResult(int("-c" in args), b"", b"")

    monkeypatch.setattr(case.module, "run_bounded", launch)
    with pytest.raises(RuntimeError, match=case.unverified):
        asyncio.run(runtime.provide())
    assert runtime.directory.exists() == cached
    assert not list(runtime.directory.parent.glob(f"{case.prefix}*"))


@pytest.mark.parametrize("kind", ["corrupt", "timeout", "failed"])
def test_styletts_runtime_failure_does_not_activate_and_retry_can_recover(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    runtime = installable(STYLETTS, tmp_path)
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


@pytest.mark.parametrize(
    ("system", "arch", "version", "supported"),
    [
        ("darwin", "arm64", "14.0", True),
        ("darwin", "arm64", "13.7", False),
        ("darwin", "x86_64", "15.1", False),
        ("linux", "arm64", "", False),
    ],
)
def test_qwen_needs_native_apple_silicon(
    system: str, arch: str, version: str, supported: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(speech_platform.sys, "platform", system)
    monkeypatch.setattr(speech_platform.platform, "machine", lambda: arch)
    monkeypatch.setattr(speech_platform.platform, "mac_ver", lambda: (version, ("", "", ""), arch))
    assert speech_platform.supports_native_speech() is supported
