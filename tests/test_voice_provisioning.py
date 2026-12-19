import asyncio
import dataclasses
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from platformdirs import user_data_path

from phrase_gym.coach import voice_provisioning
from phrase_gym.coach.agents import antigravity
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.paths import runtime_python
from phrase_gym.coach.piper_speech import PiperSpeech, configured_piper
from phrase_gym.coach.qwen_model import QwenModel
from phrase_gym.coach.qwen_runtime import QwenRuntime
from phrase_gym.coach.recognition import Recognizer
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.styletts_model import StyleTTSModel
from phrase_gym.coach.styletts_runtime import StyleTTSRuntime
from phrase_gym.coach.voice_download import DownloadError, PinnedFile
from phrase_gym.coach.voice_provisioning import PINNED_VOICES, PinnedVoice, VoiceProvisioner
from phrase_gym.coach.worker import process_once
from phrase_gym.contracts.languages import LEARNING_LANGUAGES, LearningLanguage
from tests import fake_cli
from tests.coach_client import ClientCoachApi
from tests.fake_piper import voice_setup
from tests.phrase_packages import request_status, submit_coach

APP = "io.github.andgineer.Phrase-Gym-Coach"


REAL_PINS = dict(PINNED_VOICES)
CONTENT = {
    f"{voice.name}{suffix}": f"{voice.name}{suffix} bytes".encode()
    for voice in REAL_PINS.values()
    for suffix in (".onnx", ".onnx.json")
}


@pytest.fixture(autouse=True)
def small_pins(monkeypatch: pytest.MonkeyPatch) -> None:
    for language, voice in REAL_PINS.items():
        model, config = CONTENT[f"{voice.name}.onnx"], CONTENT[f"{voice.name}.onnx.json"]
        small = dataclasses.replace(
            voice,
            model_sha256=hashlib.sha256(model).hexdigest(),
            model_size=len(model),
            config_sha256=hashlib.sha256(config).hexdigest(),
            config_size=len(config),
        )
        monkeypatch.setitem(voice_provisioning.PINNED_VOICES, language, small)


class FakeSources:
    def __init__(self, failures: int = 0):
        self.fetched: list[str] = []
        self.failures = failures

    def __call__(self, pinned: PinnedFile, destination: Path) -> None:
        self.fetched.append(pinned.url.rsplit("/", 1)[1])
        if self.failures:
            self.failures -= 1
            raise DownloadError(f"Could not download {pinned.url}: timed out")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(CONTENT[destination.name])


class FakeInstaller:
    def __init__(self) -> None:
        self.targets: list[Path] = []

    async def __call__(self, target: Path) -> Path:
        self.targets.append(target)
        python = runtime_python(target)
        python.parent.mkdir(parents=True)
        python.write_text("", encoding="utf-8")
        return python


def provisioner(tmp_path: Path, voice_file: Path, sources: FakeSources) -> VoiceProvisioner:
    return VoiceProvisioner(
        voice_file,
        tmp_path / "data" / "piper-1.8.0",
        tmp_path / "cache",
        FakeInstaller(),
        sources,
        lambda _line: None,
    )


def provide(subject: VoiceProvisioner, language: LearningLanguage) -> None:
    asyncio.run(subject.provide(language))


def test_coach_keeps_runtimes_and_models_in_one_per_user_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PHRASE_GYM_PIPER_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    if sys.platform == "win32":
        # platformdirs asks Windows for its known folders, so they cannot be redirected here.
        data = user_data_path(APP, appauthor=False)
    else:
        folders = {"darwin": "Library/Application Support", "linux": "share"}
        data = tmp_path / folders[sys.platform] / APP
    speech = configured_piper()
    assert speech.provisioner is not None
    assert speech.config_path == data / "piper-voice.json"
    assert speech.provisioner.voice_file == speech.config_path
    assert speech.provisioner.runtime_dir == data / "piper-1.8.0"
    assert speech.provisioner.cache_dir == data / "models" / "voices"
    assert QwenModel().directory.parent == data / "models"
    assert StyleTTSModel().directory.parent == data / "models"
    assert QwenRuntime().directory.parent == data
    assert StyleTTSRuntime().directory.parent == data


def test_the_environment_names_another_voice_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override = tmp_path / "elsewhere.json"
    monkeypatch.setenv("PHRASE_GYM_PIPER_CONFIG", str(override))
    speech = configured_piper()
    assert speech.provisioner is not None
    assert (speech.config_path, speech.provisioner.voice_file) == (override, override)


def test_a_first_card_installs_the_runtime_and_only_its_own_voice(tmp_path: Path) -> None:
    voice_file = tmp_path / "data" / "piper-voice.json"
    sources = FakeSources()
    subject = provisioner(tmp_path, voice_file, sources)
    lines: list[str] = []
    subject.announce = lines.append
    provide(subject, "en")
    assert sources.fetched == ["en_US-ljspeech-medium.onnx", "en_US-ljspeech-medium.onnx.json"]
    document = json.loads(voice_file.read_text(encoding="utf-8"))
    assert document["executable"] == str(runtime_python(tmp_path / "data" / "piper-1.8.0"))
    assert document["runtime_version"] == "1.8.0"
    assert document["voices"] == {"en": PINNED_VOICES["en"].entry(tmp_path / "cache")}
    assert lines == [
        "Coach is installing its Piper speech runtime once; this card takes a few minutes.",
        "Coach is downloading the English voice en_US-ljspeech-medium (0 MB) once; "
        "this card takes longer.",
    ]
    provide(subject, "en")
    assert len(sources.fetched) == 2
    assert len(lines) == 2


def test_an_existing_voice_file_is_kept_and_only_a_missing_language_is_added(
    tmp_path: Path,
) -> None:
    voice_file = voice_setup(tmp_path, languages=("en",))
    document = json.loads(voice_file.read_text(encoding="utf-8"))
    document["note"] = "kept"
    voice_file.write_text(json.dumps(document), encoding="utf-8")
    before = voice_file.read_bytes()
    sources = FakeSources()
    subject = provisioner(tmp_path, voice_file, sources)
    provide(subject, "en")
    assert voice_file.read_bytes() == before
    assert sources.fetched == []
    provide(subject, "de")
    assert sources.fetched == ["de_DE-thorsten-medium.onnx", "de_DE-thorsten-medium.onnx.json"]
    extended = json.loads(voice_file.read_text(encoding="utf-8"))
    assert extended["voices"].pop("de") == PINNED_VOICES["de"].entry(tmp_path / "cache")
    assert extended == document
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("not json", "is malformed"),
        ('{"executable": "/piper/python", "runtime_version": "1.8.0"}', "is malformed"),
        (
            '{"executable": "/piper/python", "runtime_version": "1.8.0", "model": "/m.onnx"}',
            "old single-voice format",
        ),
    ],
)
def test_an_invalid_voice_file_is_reported_and_never_replaced(
    tmp_path: Path, content: str, message: str
) -> None:
    voice_file = tmp_path / "piper-voice.json"
    voice_file.write_text(content, encoding="utf-8")
    sources = FakeSources()
    subject = provisioner(tmp_path, voice_file, sources)
    with pytest.raises(RuntimeError, match=message):
        provide(subject, "de")
    assert voice_file.read_text(encoding="utf-8") == content
    assert sources.fetched == []


def test_a_cleared_voice_cache_and_runtime_are_restored(tmp_path: Path) -> None:
    voice_file = tmp_path / "data" / "piper-voice.json"
    sources = FakeSources()
    subject = provisioner(tmp_path, voice_file, sources)
    provide(subject, "de")
    before = voice_file.read_bytes()
    (tmp_path / "cache" / "thorsten-medium" / "de_DE-thorsten-medium.onnx").unlink()
    shutil.rmtree(tmp_path / "data" / "piper-1.8.0")
    provide(subject, "de")
    assert sources.fetched[-1] == "de_DE-thorsten-medium.onnx"
    assert runtime_python(tmp_path / "data" / "piper-1.8.0").is_file()
    assert voice_file.read_bytes() == before


def test_a_corrupted_cached_voice_of_the_pinned_size_is_downloaded_again(tmp_path: Path) -> None:
    sources = FakeSources()
    subject = provisioner(tmp_path, tmp_path / "data" / "piper-voice.json", sources)
    provide(subject, "en")
    model = tmp_path / "cache" / "ljspeech-medium" / "en_US-ljspeech-medium.onnx"
    model.write_bytes(b"x" * model.stat().st_size)
    provide(subject, "en")
    assert sources.fetched[-1] == "en_US-ljspeech-medium.onnx"
    assert model.read_bytes() == CONTENT["en_US-ljspeech-medium.onnx"]


def test_the_pinned_voices_are_the_published_v1_files() -> None:
    english, german = REAL_PINS["en"], REAL_PINS["de"]
    (model, _), (config, _) = english.files(Path("/cache"))
    assert model.url == (
        "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/"
        "en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx"
    )
    assert (model.sha256, model.size, config.sha256, config.size) == (
        "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
        63_531_379,
        "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
        4_972,
    )
    assert german.model_sha256 == (
        "7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819"
    )


def test_every_catalog_language_has_a_pinned_voice_at_an_escaped_address() -> None:
    assert set(REAL_PINS) == set(LEARNING_LANGUAGES)
    (model, path), (config, _) = REAL_PINS["pt"].files(Path("/cache"))
    assert model.url.endswith("/pt/pt_PT/tug%C3%A3o/medium/pt_PT-tug%C3%A3o-medium.onnx")
    assert config.url == f"{model.url}.json"
    assert path == Path("/cache/pt_PT-tugão-medium/pt_PT-tugão-medium.onnx")
    serbian = REAL_PINS["sr"]
    assert (serbian.locale, len(serbian.model_sha256)) == ("sr-RS", 64)


def test_an_incomplete_runtime_folder_is_reported_instead_of_replaced(tmp_path: Path) -> None:
    (tmp_path / "data" / "piper-1.8.0").mkdir(parents=True)
    sources = FakeSources()
    subject = provisioner(tmp_path, tmp_path / "data" / "piper-voice.json", sources)
    with pytest.raises(RuntimeError, match="is incomplete; remove it"):
        provide(subject, "en")
    assert sources.fetched == []


def fake_german_voice(tmp_path: Path) -> tuple[PinnedVoice, dict[str, bytes]]:
    model = b"de model"
    config = json.dumps({"language": {"code": "de_DE"}, "audio": {"sample_rate": 22_050}})
    pinned = PinnedVoice(
        language="German",
        name="de_DE-test",
        folder="test",
        revision="v1.0.0",
        source="de",
        locale="de-DE",
        model_sha256=hashlib.sha256(model).hexdigest(),
        model_size=len(model),
        config_sha256=hashlib.sha256(config.encode()).hexdigest(),
        config_size=len(config),
    )
    return pinned, {"de_DE-test.onnx": model, "de_DE-test.onnx.json": config.encode()}


def test_a_failed_download_is_retryable_while_the_other_language_keeps_working(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    gemini = GeminiCli(
        str(fake_cli.executable(tmp_path, "gemini")),
        timeout=10,
        attempts=tmp_path / "attempts",
        launch_delay=0,
    )
    recognizer = Recognizer(gemini, gemini.attempts)
    pinned, files = fake_german_voice(tmp_path)
    monkeypatch.setitem(voice_provisioning.PINNED_VOICES, "de", pinned)
    attempts: list[str] = []

    def downloader(file: PinnedFile, destination: Path) -> None:
        attempts.append(file.url)
        if len(attempts) == 1:
            raise DownloadError(f"Could not download {file.url}: timed out")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(files[destination.name])

    voice_file = voice_setup(tmp_path, languages=("en",))
    subject = provisioner(tmp_path, voice_file, FakeSources())
    subject.downloader = downloader
    speech = PiperSpeech(voice_file, timeout=30, provisioner=subject)
    api = ClientCoachApi(client)

    def send(text: str, language: str) -> str:
        sent = submit_coach(client, text, language)
        assert process_once(api, recognizer, SpeechRouter(speech))
        return request_status(client, sent.json()["request_id"])["status"]

    assert send("Tisch", "de") == "error"
    [item] = client.get("/api/coach/inbox").json()["items"]
    assert (item["learning_language"], item["outcome"]) == ("de", "failed")
    assert "Could not download" in item["reason"]
    [notice] = client.get("/api/practice/facts", params={"language": "en"}).json()["notices"]
    assert notice["retry_helps"]
    assert send("colour", "en") == "added"
    client.post(f"/api/coach/requests/{notice['package_id']}/retry")
    assert process_once(api, recognizer, SpeechRouter(speech))
    assert request_status(client, notice["package_id"])["status"] == "added"
    assert client.get("/api/coach/inbox").json()["items"] == []
    assert (
        json.loads(voice_file.read_text(encoding="utf-8"))["voices"]["de"]["voice"] == "de_DE-test"
    )
