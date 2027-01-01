from pathlib import Path

from phrase_gym.coach.voice_model import VoiceModel

STYLETTS_MODEL = VoiceModel(
    name="StyleTTS2",
    voice="StyleTTS2 Serbian voice",
    prefix="styletts",
    repository="adlinga/styletts2-76m-serbian",
    revision="5b451e8a938f94b4c38b6158fc72be74c67a0a09",
    manifest=Path(__file__).with_name("styletts_model_files.json"),
)
