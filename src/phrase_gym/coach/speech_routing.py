import sys
from dataclasses import dataclass

from phrase_gym.coach.piper_speech import configured_piper
from phrase_gym.coach.qwen_profiles import PROFILES
from phrase_gym.coach.qwen_speech import QwenSpeech
from phrase_gym.coach.speech_backend import Speak, SpeechBackend
from phrase_gym.coach.speech_platform import styletts_build, supports_native_speech
from phrase_gym.coach.styletts_speech import StyleTTSSpeech
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.reference_wav import validate_wav


@dataclass
class SpeechRouter:
    piper: SpeechBackend
    qwen: SpeechBackend | None = None
    serbian: SpeechBackend | None = None

    async def provide_voice(self, language: LearningLanguage) -> Speak:
        if language == "sr" and self.serbian is not None:
            print("Coach is using StyleTTS2 businessman for Serbian.", file=sys.stderr, flush=True)
            return await self.serbian.provide_voice(language)
        if language not in PROFILES or self.qwen is None:
            print(
                f"Coach is using Piper for {language} reference audio.",
                file=sys.stderr,
                flush=True,
            )
            return await self.piper.provide_voice(language)

        speak = await self.qwen.provide_voice(language)
        print(f"Coach is using Qwen for {language} reference audio.", file=sys.stderr, flush=True)

        async def speak_reference(text: str) -> bytes:
            audio = await speak(text)
            validate_wav(audio)
            return audio

        return speak_reference


def configured_speech() -> SpeechRouter:
    piper = configured_piper()
    qwen = QwenSpeech() if not piper.fake and supports_native_speech() else None
    serbian = StyleTTSSpeech() if not piper.fake and styletts_build() else None
    return SpeechRouter(piper, qwen, serbian)
