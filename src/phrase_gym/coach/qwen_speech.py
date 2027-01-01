import json
import os
import tempfile
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from phrase_gym.coach.bounded_process import OutputLimitError, run_bounded
from phrase_gym.coach.qwen_model import QWEN_MODEL
from phrase_gym.coach.qwen_profiles import PROFILES, delivery_instruction
from phrase_gym.coach.qwen_runtime import QwenRuntime
from phrase_gym.coach.speech_backend import Speak
from phrase_gym.coach.voice_model import VoiceModel
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.reference_wav import (
    MAX_REFERENCE_BYTES,
    MIN_WAV_BYTES,
    pcm_wav,
    validate_wav,
)

SYNTHESIS_TIMEOUT = 180
MAX_STDERR_BYTES = 64 * 1024
SAMPLE_RATE = 24_000
MIN_TOKEN_BUDGET = 65
MAX_INITIAL_TOKEN_BUDGET = 384
SCRIPT = Path(__file__).with_name("qwen_generate.py")


def token_budget(text: str) -> int:
    return min(
        MAX_INITIAL_TOKEN_BUDGET,
        max(MIN_TOKEN_BUDGET, len(text) // 2, len(text.split()) * 6),
    )


@dataclass
class QwenSpeech:
    runtime: QwenRuntime = field(default_factory=QwenRuntime)
    model: VoiceModel = QWEN_MODEL

    async def provide_voice(self, language: LearningLanguage) -> Speak:
        if language not in PROFILES:
            raise RuntimeError("Qwen does not support this Coach language")
        executable = await self.runtime.provide()
        return partial(
            self.synthesize,
            executable=executable,
            model=self.model.provide(),
            language=language,
        )

    async def synthesize(
        self,
        text: str,
        *,
        executable: Path,
        model: Path,
        language: LearningLanguage = "en",
    ) -> bytes:
        profile = PROFILES[language]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request = root / "input.json"
            request.write_text(
                json.dumps(
                    {
                        "text": text,
                        "instruction": delivery_instruction(text, language),
                        "budget": token_budget(text),
                        "language": profile.codec,
                        "speaker": profile.speaker,
                    },
                ),
                encoding="utf-8",
            )
            try:
                output = await run_bounded(
                    executable,
                    ["-I", str(SCRIPT), str(model), str(request)],
                    cwd=root,
                    environment={
                        "PATH": os.defpath,
                        "LANG": "C.UTF-8",
                        "HF_HUB_OFFLINE": "1",
                        "HF_HUB_DISABLE_TELEMETRY": "1",
                        "HF_HOME": str(root),
                    },
                    timeout=SYNTHESIS_TIMEOUT,
                    stdout_limit=MAX_REFERENCE_BYTES - MIN_WAV_BYTES,
                    stderr_limit=MAX_STDERR_BYTES,
                )
            except TimeoutError:
                raise RuntimeError("Qwen synthesis timed out. Retry the card.") from None
            except OutputLimitError:
                raise RuntimeError(
                    "Qwen synthesis exceeded its output limit. Retry with shorter wording.",
                ) from None
        if output.returncode:
            raise RuntimeError("Qwen could not synthesize a complete reference. Retry the card.")
        audio = pcm_wav(output.stdout, SAMPLE_RATE)
        validate_wav(audio, SAMPLE_RATE)
        return audio
