import sys
from dataclasses import dataclass

from phrase_gym.coach.piper_speech import configured_piper
from phrase_gym.coach.qwen_speech import QwenSpeech
from phrase_gym.coach.speech_backend import Speak, SpeechBackend
from phrase_gym.coach.speech_platform import supports_native_speech
from phrase_gym.coach.styletts_speech import StyleTTSSpeech
from phrase_gym.contracts.coach_contracts import CoachSpeechBackend
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.reference_wav import validate_wav

EXPECTED_FAILURES = (OSError, ValueError, RuntimeError)
QWEN_UNSUPPORTED = "Qwen needs an Apple silicon Mac with native Python 3.13 and macOS 14 or later."


@dataclass
class SpeechRouter:
    piper: SpeechBackend
    qwen: SpeechBackend | None = None
    serbian: SpeechBackend | None = None

    async def provide_voice(self, language: LearningLanguage, backend: CoachSpeechBackend) -> Speak:
        if language == "sr" and self.serbian is not None:
            print("Coach is using StyleTTS2 businessman for Serbian.", file=sys.stderr, flush=True)
            return await self.serbian.provide_voice(language)
        # English settings never change other languages' voices.
        if language != "en" or backend == "piper":
            print(
                f"Coach is using Piper for {language} reference audio.",
                file=sys.stderr,
                flush=True,
            )
            return await self.piper.provide_voice(language)
        try:
            if self.qwen is None:
                raise RuntimeError(QWEN_UNSUPPORTED)
            speak = await self.qwen.provide_voice(language)
        except EXPECTED_FAILURES as error:
            if backend == "qwen":
                raise
            return await self._fallback(language, "setup", error)

        print(f"Coach is using Qwen for {language} reference audio.", file=sys.stderr, flush=True)

        async def speak_english(text: str) -> bytes:
            try:
                audio = await speak(text)
                validate_wav(audio)
                return audio
            except EXPECTED_FAILURES as error:
                if backend == "qwen":
                    raise
                piper = await self._fallback(language, "synthesis", error)
                return await piper(text)

        return speak_english

    async def _fallback(self, language: LearningLanguage, step: str, error: Exception) -> Speak:
        print(
            f"Coach is using Piper after Qwen {step} was unavailable: {error}",
            file=sys.stderr,
            flush=True,
        )
        return await self.piper.provide_voice(language)


def configured_speech() -> SpeechRouter:
    piper = configured_piper()
    qwen = QwenSpeech() if not piper.fake and supports_native_speech() else None
    serbian = StyleTTSSpeech() if not piper.fake and supports_native_speech() else None
    return SpeechRouter(piper, qwen, serbian)
