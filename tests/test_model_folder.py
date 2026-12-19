import json
import os
from pathlib import Path

import pytest

from phrase_gym.coach import model_folder, paths
from phrase_gym.coach.model_folder import MODEL_FOLDERS, move_cached_models


@pytest.fixture
def folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    cache, data = tmp_path / "cache", tmp_path / "data"
    monkeypatch.delenv("PHRASE_GYM_PIPER_CONFIG", raising=False)
    monkeypatch.setattr(paths, "coach_cache_dir", lambda: cache)
    monkeypatch.setattr(paths, "coach_models_dir", lambda: data / "models")
    monkeypatch.setattr(model_folder, "voice_dir", lambda: data / "models" / "voices")
    monkeypatch.setattr(model_folder, "configured_voice_file", lambda: data / "piper-voice.json")
    return cache, data


def put(path: Path, content: str = "weights") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def voice_file(data: Path, voice: Path) -> Path:
    document = {
        "executable": "/piper/python",
        "runtime_version": "1.8.0",
        "voices": {"en": {"model": str(voice), "config": f"{voice}.json"}},
    }
    return put(data / "piper-voice.json", json.dumps(document))


@pytest.mark.parametrize("same_disk", [True, False])
def test_downloaded_models_move_beside_the_runtimes_and_keep_working(
    folders: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch, same_disk: bool
) -> None:
    cache, data = folders
    for name in MODEL_FOLDERS:
        put(cache / name / "nested" / "model.safetensors", name)
    voice = put(cache / "voices" / "ljspeech" / "en.onnx")
    put(cache / "voices" / "ljspeech" / "en.onnx.json")
    attempt = put(cache / "attempts" / "log.txt")
    listed = voice_file(data, voice)
    if not same_disk:

        def refuse(_source: str, _target: str) -> None:
            raise OSError("cross-device link")

        monkeypatch.setattr(os, "link", refuse)

    move_cached_models()

    for name in MODEL_FOLDERS:
        moved = data / "models" / name / "nested" / "model.safetensors"
        assert moved.read_text(encoding="utf-8") == name
        assert not (cache / name).exists()
    moved_voice = data / "models" / "voices" / "ljspeech" / "en.onnx"
    entry = json.loads(listed.read_text(encoding="utf-8"))["voices"]["en"]
    assert entry == {"model": str(moved_voice), "config": f"{moved_voice}.json"}
    assert moved_voice.is_file()
    assert attempt.is_file()
    before = listed.read_bytes()
    move_cached_models()
    assert listed.read_bytes() == before


def test_an_interrupted_move_finishes_on_the_next_start(folders: tuple[Path, Path]) -> None:
    cache, data = folders
    name = MODEL_FOLDERS[0]
    put(cache / name / "model.safetensors")
    put(data / "models" / f".{name}.moving" / "half")
    voice = put(data / "models" / "voices" / "ljspeech" / "en.onnx")
    put(voice.with_name("en.onnx.json"))
    listed = voice_file(data, cache / "voices" / "ljspeech" / "en.onnx")

    move_cached_models()

    assert [path.name for path in (data / "models" / name).iterdir()] == ["model.safetensors"]
    assert not (data / "models" / f".{name}.moving").exists()
    assert json.loads(listed.read_text(encoding="utf-8"))["voices"]["en"]["model"] == str(voice)


def test_existing_models_and_the_learners_own_voice_paths_are_left_alone(
    folders: tuple[Path, Path], tmp_path: Path
) -> None:
    cache, data = folders
    name = MODEL_FOLDERS[0]
    put(cache / name / "model.safetensors", "old")
    current = put(data / "models" / name / "model.safetensors", "current")
    listed = voice_file(data, put(tmp_path / "own" / "en.onnx"))
    before = listed.read_bytes()

    move_cached_models()

    assert current.read_text(encoding="utf-8") == "current"
    assert (cache / name / "model.safetensors").is_file()
    assert listed.read_bytes() == before


def test_a_failed_move_is_reported_and_coach_still_starts(
    folders: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    cache, data = folders
    put(cache / MODEL_FOLDERS[0] / "model.safetensors")
    put(data / "models", "a file in the way")
    move_cached_models()
    assert "could not move its downloaded voices" in capsys.readouterr().err
    assert (cache / MODEL_FOLDERS[0] / "model.safetensors").is_file()
