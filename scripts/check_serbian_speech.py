"""Install the pinned StyleTTS2 runtime on this machine and synthesize real Serbian speech."""

import argparse
import asyncio
import io
import time
import wave
from pathlib import Path

from phrase_gym.coach.speech_platform import styletts_build
from phrase_gym.coach.styletts_runtime import RUNTIME_FOLDER, StyleTTSRuntime
from phrase_gym.coach.styletts_speech import StyleTTSSpeech

SENTENCES = (
    "Vidimo se sutra u pozorištu, ako ne bude padala kiša.",
    "Видимо се сутра у позоришту, ако не буде падала киша.",
)
# Timing follows the predicted phonemes and stress, so the accepted macOS length must recur.
SECONDS = 5.025
TOLERANCE = 0.1


async def check(folder: Path) -> None:
    print(f"Build: {styletts_build()}")
    folder.mkdir(parents=True, exist_ok=True)
    # Account names, and so runtime folders, can be Cyrillic.
    speech = StyleTTSSpeech(StyleTTSRuntime(folder / "Ученик" / RUNTIME_FOLDER))
    for number, text in enumerate(SENTENCES, 1):
        started = time.monotonic()
        speak = await speech.provide_voice("sr")
        ready = time.monotonic()
        audio = await speak(text)
        finished = time.monotonic()
        (folder / f"serbian-{number}.wav").write_bytes(audio)
        with wave.open(io.BytesIO(audio)) as sound:
            seconds = sound.getnframes() / sound.getframerate()
        print(
            f"Sentence {number}: {seconds:.3f} s of speech; "
            f"voice ready in {ready - started:.0f} s, synthesized in {finished - ready:.0f} s",
            flush=True,
        )
        if abs(seconds - SECONDS) > TOLERANCE:
            raise SystemExit(f"Expected {SECONDS} s of speech")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Where to put the runtime and the recordings")
    asyncio.run(check(parser.parse_args().folder))
