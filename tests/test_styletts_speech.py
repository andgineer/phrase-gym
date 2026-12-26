import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from phrase_gym.coach import speech_routing, styletts_speech
from phrase_gym.coach.bounded_process import OutputLimitError, ProcessResult
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.styletts_speech import StyleTTSSpeech
from phrase_gym.coach.worker import process_once
from phrase_gym.contracts.coach_contracts import BasicCard
from phrase_gym.contracts.reference_wav import pcm_wav
from phrase_gym.contracts.sentence_contracts import PuzzlePart
from tests.coach_client import ClientCoachApi
from tests.phrase_packages import request_status, spoken_reference, submit_coach
from tests.test_coach_speech_routing import FakeVoice


@pytest.mark.parametrize("choice", ["auto", "piper", "qwen"])
@pytest.mark.parametrize("failure", ["", "setup", "synthesis"])
def test_serbian_choice_ignores_english_setting_without_fallback(choice, failure):
    calls = []
    speech = SpeechRouter(
        FakeVoice("Piper", calls), None, FakeVoice("StyleTTS2", calls, failure=failure)
    )

    async def run():
        speak = await speech.provide_voice("sr", choice)
        await speak("vidimo se sutra")

    if failure:
        with pytest.raises(RuntimeError, match=f"StyleTTS2 {failure} failed"):
            asyncio.run(run())
    else:
        asyncio.run(run())
    assert not any(name.startswith("Piper") for name, _ in calls)


def test_configured_speech_is_lazy_platform_scoped_and_fake_safe(monkeypatch):
    monkeypatch.setattr(speech_routing, "supports_native_speech", lambda: True)
    monkeypatch.setenv("PHRASE_GYM_FAKE_TTS", "1")
    assert speech_routing.configured_speech().serbian is None
    monkeypatch.delenv("PHRASE_GYM_FAKE_TTS")
    assert isinstance(speech_routing.configured_speech().serbian, StyleTTSSpeech)
    monkeypatch.setattr(speech_routing, "supports_native_speech", lambda: False)
    assert speech_routing.configured_speech().serbian is None


@pytest.mark.parametrize("failure", [None, "timeout", "limit", "process", "empty"])
def test_synthesis_uses_isolated_cpu_process_and_validates_audio(tmp_path, monkeypatch, failure):
    verified = []
    model = SimpleNamespace(provide=lambda: verified.append(True) or tmp_path)
    speech = StyleTTSSpeech(model=model)

    async def run(executable, args, **kwargs):
        assert executable == tmp_path / "python"
        assert args[:2] == ["-I", "-B"]
        assert json.loads(Path(args[-1]).read_text(encoding="utf-8")) == {"text": "видимо се сутра"}
        assert kwargs["cwd"] != tmp_path
        assert "SECRET" not in kwargs["environment"]
        assert kwargs["environment"]["HF_HUB_OFFLINE"] == "1"
        assert kwargs["timeout"] == 180
        assert verified
        if failure == "timeout":
            raise TimeoutError
        if failure == "limit":
            raise OutputLimitError
        return ProcessResult(
            int(failure == "process"), b"" if failure == "empty" else b"\x01\x00" * 48, b""
        )

    monkeypatch.setenv("SECRET", "excluded")
    monkeypatch.setattr(styletts_speech, "run_bounded", run)
    result = speech.synthesize("видимо се сутра", executable=tmp_path / "python", model=tmp_path)
    if failure:
        with pytest.raises((RuntimeError, ValueError)):
            asyncio.run(result)
    else:
        assert asyncio.run(result) == pcm_wav(b"\x01\x00" * 48, 24_000)


@pytest.mark.parametrize("failure", ["", "setup", "synthesis"])
def test_worker_serbian_publication_or_explicit_retry_preserves_reference(client, failure):
    card = BasicCard(
        target="vidimo se",
        text="vidimo se sutra",
        hidden=[PuzzlePart(text="vidimo se")],
        instruction="Dopuni.",
    )

    class Preparer:
        async def prepare(self, request):
            return card

    calls = []
    voice = FakeVoice("StyleTTS2", calls, failure=failure)
    router = SpeechRouter(FakeVoice("Piper", calls), None, voice)
    api = ClientCoachApi(client)
    request = submit_coach(client, "vidimo se", "sr").json()["request_id"]
    assert process_once(api, Preparer(), router)
    if failure:
        assert request_status(client, request)["status"] == "error"
        assert not client.get("/api/phrases?language=sr").json()["items"]
        assert not process_once(api, Preparer(), router)
        assert client.post(f"/api/coach/requests/{request}/retry").is_success
        voice.failure = ""
        assert process_once(api, Preparer(), router)
    [phrase] = client.get("/api/phrases?language=sr").json()["items"]
    reference = spoken_reference(client, phrase["id"])
    duplicate = submit_coach(client, "vidimo se", "sr").json()["request_id"]
    assert process_once(api, Preparer(), router)
    assert request_status(client, duplicate)["added_count"] == 0
    assert spoken_reference(client, phrase["id"]) == reference
    assert not any(name.startswith("Piper") for name, _ in calls)
