import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from phrase_gym.coach import qwen_speech
from phrase_gym.coach.bounded_process import ProcessResult
from phrase_gym.coach.qwen_profiles import PROFILES, delivery_instruction
from phrase_gym.coach.qwen_speech import QwenSpeech
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.worker import process_once
from phrase_gym.contracts.languages import LEARNING_LANGUAGES
from phrase_gym.contracts.reference_wav import pcm_wav
from tests.coach_client import ClientCoachApi
from tests.phrase_packages import request_status
from tests.test_coach_speech_routing import FakePreparer, FakeVoice, submit

EXPECTED = {
    "en": ("english", "Aiden"),
    "de": ("german", "Aiden"),
    "es": ("spanish", "Aiden"),
    "fr": ("french", "Aiden"),
    "it": ("italian", "Aiden"),
    "ko": ("korean", "Sohee"),
    "pt": ("portuguese", "Aiden"),
    "ru": ("russian", "Aiden"),
    "zh": ("chinese", "Vivian"),
}
AUDIO = pcm_wav(b"\x01\x00" * 48, 24_000)


@pytest.mark.parametrize("language", EXPECTED)
def test_each_codec_language_and_speaker_reaches_the_child(language, tmp_path, monkeypatch):
    calls = []

    async def launch(_program, args, **kwargs):
        request = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
        assert (request["language"], request["speaker"]) == EXPECTED[language]
        assert request["text"] == "verbatim text?"
        assert request["instruction"] == delivery_instruction("verbatim text?", language)
        if language != "en":
            assert "American English" not in request["instruction"]
        calls.append(request)
        return ProcessResult(0, b"\x01\x00" * 48, b"")

    monkeypatch.setattr(qwen_speech, "run_bounded", launch)
    voice = QwenSpeech(
        Mock(provide=AsyncMock(return_value=tmp_path / "python")),
        Mock(provide=Mock(return_value=tmp_path)),
    )
    speak = asyncio.run(voice.provide_voice(language))
    assert asyncio.run(speak("verbatim text?")) == AUDIO
    assert len(calls) == 1


@pytest.mark.parametrize("language", EXPECTED)
@pytest.mark.parametrize("failure", ["", "setup", "synthesis", "truncated"])
def test_worker_prefers_qwen_and_requires_deliberate_retry(client, language, failure):
    calls = []
    choice = "auto" if language == "en" else "piper"
    request = submit(client, language, choice)
    voice = FakeVoice("Qwen", calls, AUDIO, failure)
    speech = SpeechRouter(FakeVoice("Piper", calls), voice)
    api, prep = ClientCoachApi(client), FakePreparer(calls)
    assert process_once(api, prep, speech)
    if failure:
        assert request_status(client, request)["status"] == "error"
        assert not client.get(f"/api/phrases?language={language}").json()["items"]
        assert not process_once(api, prep, speech)
        assert calls.count(("prepare", request)) == (0 if failure == "setup" else 1)
        assert client.post(f"/api/coach/requests/{request}/retry").is_success
        voice.failure = ""
        assert process_once(api, prep, speech)
    assert request_status(client, request)["added_count"] == 1
    [phrase] = client.get(f"/api/phrases?language={language}").json()["items"]
    assert client.get(f"/api/phrases/{phrase['id']}/reference").content == AUDIO
    assert not any(name.startswith("Piper") for name, _ in calls)


@pytest.mark.parametrize("language", LEARNING_LANGUAGES)
@pytest.mark.parametrize("qwen_host", [False, True])
def test_piper_serves_only_codec_or_host_boundary_and_english_override(language, qwen_host):
    calls = []
    router = SpeechRouter(
        FakeVoice("Piper", calls), FakeVoice("Qwen", calls, AUDIO) if qwen_host else None
    )
    for choice in ("auto", "piper", "qwen"):
        calls.clear()
        if language == "en" and choice == "qwen" and not qwen_host:
            with pytest.raises(RuntimeError, match="Apple silicon"):
                asyncio.run(router.provide_voice(language, choice))
            continue
        asyncio.run(router.provide_voice(language, choice))
        expected = (
            "Qwen"
            if qwen_host and language in EXPECTED and not (language == "en" and choice == "piper")
            else "Piper"
        )
        assert calls == [(expected + " setup", language)]
    assert set(PROFILES) == set(EXPECTED)
