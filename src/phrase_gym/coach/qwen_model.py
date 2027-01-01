from pathlib import Path

from phrase_gym.coach.voice_model import VoiceModel

QWEN_MODEL = VoiceModel(
    name="Qwen",
    voice="Qwen multilingual voice",
    prefix="qwen",
    repository="mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit",
    revision="41d3337e8b7f2843a75841595fc14e4b9a7a4b96",
    manifest=Path(__file__).with_name("qwen_model_files.json"),
)
