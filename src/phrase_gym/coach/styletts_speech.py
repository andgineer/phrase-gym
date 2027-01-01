import json
import os
import tempfile
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from phrase_gym.coach.bounded_process import OutputLimitError, run_bounded
from phrase_gym.coach.speech_backend import Speak
from phrase_gym.coach.styletts_model import STYLETTS_MODEL
from phrase_gym.coach.styletts_runtime import StyleTTSRuntime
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
SCRIPT = Path(__file__).with_name("styletts_generate.py")


@dataclass
class StyleTTSSpeech:
    runtime: StyleTTSRuntime = field(default_factory=StyleTTSRuntime)
    model: VoiceModel = STYLETTS_MODEL

    async def provide_voice(self, language: LearningLanguage) -> Speak:
        if language != "sr":
            raise RuntimeError("StyleTTS2 is configured only for Serbian")
        executable = await self.runtime.provide()
        return partial(self.synthesize, executable=executable, model=self.model.provide())

    async def synthesize(self, text: str, *, executable: Path, model: Path) -> bytes:
        self.model.provide()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request = root / "input.json"
            request.write_text(
                json.dumps(
                    {
                        "text": text,
                    },
                ),
                encoding="utf-8",
            )
            try:
                output = await run_bounded(
                    executable,
                    ["-I", "-B", str(SCRIPT), str(model), str(request)],
                    cwd=root,
                    environment={
                        "PATH": os.defpath,
                        "HOME": str(root),
                        "OMP_NUM_THREADS": "2",
                        "MKL_NUM_THREADS": "2",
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
                raise RuntimeError("StyleTTS2 synthesis timed out. Retry the card.") from None
            except OutputLimitError:
                raise RuntimeError(
                    "StyleTTS2 synthesis exceeded its output limit. Retry with shorter wording.",
                ) from None
        if output.returncode:
            raise RuntimeError(
                "StyleTTS2 could not synthesize a complete Serbian reference. Retry the card.",
            )
        audio = pcm_wav(output.stdout, SAMPLE_RATE)
        validate_wav(audio, SAMPLE_RATE)
        return audio
