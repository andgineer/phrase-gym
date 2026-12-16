from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach import qwen_runtime
from phrase_gym.coach.bounded_process import OutputLimitError, ProcessResult
from phrase_gym.coach.qwen_runtime import QwenRuntime
from phrase_gym.coach.qwen_speech import QwenSpeech
from phrase_gym.coach.speech_backend import Speak
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.worker import process_once
from phrase_gym.contracts.coach_contracts import BasicCard, CoachClaim, CoachSpeechBackend
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.reference_wav import pcm_wav
from tests.coach_client import ClientCoachApi
from tests.phrase_packages import request_status, submit_coach

ENGLISH_CARD = BasicCard(
    target="sign off",
    text="Can you sign off on the draft?",
    cue="Can you __________ on the draft?",
    instruction="Complete the sentence.",
)
GERMAN_CARD = BasicCard(
    target="Tisch",
    text="Das Buch liegt auf dem Tisch.",
    cue="Das Buch liegt auf dem __________.",
    instruction="Ergänze den Satz.",
)
QWEN_AUDIO = pcm_wav(b"\x01\x00" * 48, 24_000)
PIPER_AUDIO = pcm_wav(b"\x02\x00" * 48, 22_050)


@dataclass
class FakeVoice:
    name: str
    calls: list[tuple[str, str]]
    audio: bytes = PIPER_AUDIO
    failure: str = ""

    async def provide_voice(self, language: LearningLanguage) -> Speak:
        self.calls.append((f"{self.name} setup", language))
        if self.failure == "setup":
            raise RuntimeError(f"{self.name} setup failed")

        async def speak(text: str) -> bytes:
            self.calls.append((self.name, text))
            if self.failure == "synthesis":
                raise RuntimeError(f"{self.name} synthesis failed")
            if self.failure == "truncated":
                return self.audio[:-4]
            return self.audio

        return speak


@dataclass
class FakePreparer:
    calls: list[tuple[str, str]]

    async def prepare(self, request: CoachClaim) -> BasicCard:
        self.calls.append(("prepare", request.package_id))
        return ENGLISH_CARD if request.learning_language == "en" else GERMAN_CARD


def submit(client: TestClient, language: LearningLanguage, choice: CoachSpeechBackend) -> str:
    target = ENGLISH_CARD.target if language == "en" else GERMAN_CARD.target
    sent = submit_coach(client, target, language)
    settings = client.get("/api/settings").json()
    assert settings["coach_speech_backend"] == "auto"
    if choice != "auto":
        saved = client.put("/api/settings", json=settings | {"coach_speech_backend": choice})
        assert saved.json()["coach_speech_backend"] == choice
    return sent.json()["request_id"]


@pytest.mark.parametrize(
    ("language", "choice", "qwen_host", "chosen"),
    [
        ("en", "auto", True, "Qwen"),
        ("en", "auto", False, "Piper"),
        ("en", "piper", True, "Piper"),
        ("en", "qwen", True, "Qwen"),
        ("de", "auto", True, "Piper"),
        ("de", "qwen", False, "Piper"),
        ("sr", "auto", True, "Piper"),
        ("sr", "qwen", False, "Piper"),
    ],
)
def test_worker_routes_only_new_audio_and_publishes_once(
    client: TestClient,
    language: LearningLanguage,
    choice: CoachSpeechBackend,
    qwen_host: bool,
    chosen: str,
) -> None:
    calls: list[tuple[str, str]] = []
    request = submit(client, language, choice)
    piper = FakeVoice("Piper", calls)
    qwen = FakeVoice("Qwen", calls, QWEN_AUDIO) if qwen_host else None
    api, prep, speech = ClientCoachApi(client), FakePreparer(calls), SpeechRouter(piper, qwen)

    assert process_once(api, prep, speech)
    assert not process_once(api, prep, speech)
    card = ENGLISH_CARD if language == "en" else GERMAN_CARD
    assert calls == [(f"{chosen} setup", language), ("prepare", request), (chosen, card.text)]
    assert request_status(client, request)["added_count"] == 1
    [item] = client.get(f"/api/phrases?language={language}").json()["items"]
    reference = f"/api/phrases/{item['id']}/reference"
    raw = client.get(reference).content
    assert raw == (QWEN_AUDIO if chosen == "Qwen" else PIPER_AUDIO)

    settings = client.get("/api/settings").json()
    opposite = "auto" if choice == "piper" else "piper"
    changed = client.put("/api/settings", json=settings | {"coach_speech_backend": opposite})
    assert changed.json()["coach_speech_backend"] == opposite
    resubmitted = submit_coach(client, card.target, language).json()["request_id"]
    assert resubmitted != request
    # The repeated card matches the first exactly, so the first keeps its original reference.
    assert process_once(api, prep, speech)
    assert request_status(client, resubmitted)["added_count"] == 0
    assert len(client.get(f"/api/phrases?language={language}").json()["items"]) == 1
    assert client.get(reference).content == raw


@pytest.mark.parametrize("failure", ["setup", "synthesis", "truncated"])
def test_automatic_qwen_failure_falls_back_without_preparing_twice(
    client: TestClient, capsys: pytest.CaptureFixture[str], failure: str
) -> None:
    calls: list[tuple[str, str]] = []
    request = submit(client, "en", "auto")
    speech = SpeechRouter(FakeVoice("Piper", calls), FakeVoice("Qwen", calls, QWEN_AUDIO, failure))

    assert process_once(ClientCoachApi(client), FakePreparer(calls), speech)

    assert calls.count(("prepare", request)) == 1
    assert calls[-1] == ("Piper", ENGLISH_CARD.text)
    assert request_status(client, request)["added_count"] == 1
    [item] = client.get("/api/phrases?language=en").json()["items"]
    assert client.get(f"/api/phrases/{item['id']}/reference").content == PIPER_AUDIO
    assert f"using Piper after Qwen {'setup' if failure == 'setup' else 'synthesis'}" in (
        capsys.readouterr().err
    )


@pytest.mark.parametrize(
    ("choice", "qwen_failure", "piper_failure", "prepared", "error"),
    [
        ("qwen", "unsupported", "", False, "Apple silicon"),
        ("qwen", "setup", "", False, "Qwen setup failed"),
        ("qwen", "synthesis", "", True, "Qwen synthesis failed"),
        ("qwen", "truncated", "", True, "reference audio is incomplete"),
        ("auto", "setup", "setup", False, "Piper setup failed"),
        ("auto", "synthesis", "synthesis", True, "Piper synthesis failed"),
    ],
)
def test_unavailable_speech_is_retryable_without_publishing(
    client: TestClient,
    choice: CoachSpeechBackend,
    qwen_failure: str,
    piper_failure: str,
    prepared: bool,
    error: str,
) -> None:
    calls: list[tuple[str, str]] = []
    request = submit(client, "en", choice)
    qwen = (
        FakeVoice("Qwen", calls, QWEN_AUDIO, qwen_failure)
        if qwen_failure != "unsupported"
        else None
    )
    speech = SpeechRouter(FakeVoice("Piper", calls, failure=piper_failure), qwen)

    assert process_once(ClientCoachApi(client), FakePreparer(calls), speech)

    assert (("prepare", request) in calls) == prepared
    assert (("Piper setup", "en") in calls) == (choice == "auto")
    [notice] = client.get("/api/coach/inbox").json()["items"]
    assert error in notice["reason"]
    assert notice["outcome"] == "failed"
    assert not client.get("/api/phrases?language=en").json()["items"]
    assert client.post(f"/api/coach/requests/{request}/retry").json()["request_id"] == request


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (TimeoutError(), "Qwen runtime installation timed out"),
        (OutputLimitError(), "Qwen runtime installation exceeded its diagnostic output limit"),
        (PermissionError("permission denied"), "Qwen could not run its runtime installer"),
    ],
)
def test_qwen_installer_failure_is_acknowledged_before_a_deliberate_retry(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: OSError | OutputLimitError,
    reason: str,
) -> None:
    manifest = tmp_path / "runtime.json"
    manifest.write_text("{}", encoding="utf-8")
    runtime = QwenRuntime(tmp_path / "runtime", manifest)
    attempts = []

    async def fail_install(
        _program: Path,
        args: list[str],
        _cwd: Path,
        _timeout: float,
    ) -> ProcessResult:
        attempts.append(args)
        raise failure

    monkeypatch.setattr(qwen_runtime, "_run", fail_install)
    calls: list[tuple[str, str]] = []
    request = submit(client, "en", "qwen")
    api, prep = ClientCoachApi(client), FakePreparer(calls)
    speech = SpeechRouter(FakeVoice("Piper", calls), QwenSpeech(runtime=runtime))

    assert process_once(api, prep, speech)
    assert request_status(client, request)["status"] == "error"
    [notice] = client.get("/api/coach/inbox").json()["items"]
    assert notice["outcome"] == "failed" and reason in notice["reason"]
    assert not process_once(api, prep, speech)
    assert len(attempts) == 1 and not calls
    assert not client.get("/api/phrases?language=en").json()["items"]
    assert not runtime.directory.exists()

    settings = client.get("/api/settings").json()
    assert client.put("/api/settings", json=settings | {"coach_speech_backend": "piper"}).is_success
    retry = client.post(f"/api/coach/requests/{request}/retry")
    assert retry.json()["request_id"] == request
    assert process_once(api, prep, speech)
    assert calls == [("Piper setup", "en"), ("prepare", request), ("Piper", ENGLISH_CARD.text)]
    assert request_status(client, request)["added_count"] == 1
