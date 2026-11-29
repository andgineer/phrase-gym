import json
import os
import tempfile
from pathlib import Path
from typing import Any, cast

from platformdirs import user_cache_path, user_data_path

COACH_APP = "io.github.andgineer.Phrase-Gym-Coach"
RUNTIME_FIELDS = ("executable", "runtime_version")
VOICE_FIELDS = ("model", "model_sha256", "config", "config_sha256")
OLD_FORMAT = (
    "The voice file uses the old single-voice format; move its voice fields under voices.en "
    "(see the Coach voices guide)"
)


def coach_data_dir() -> Path:
    return user_data_path(COACH_APP, appauthor=False)


def voice_cache_dir() -> Path:
    return user_cache_path(COACH_APP, appauthor=False) / "voices"


def configured_voice_file() -> Path:
    override = os.environ.get("PHRASE_GYM_PIPER_CONFIG")
    return Path(override) if override else coach_data_dir() / "piper-voice.json"


def strings(decoded: object, required: tuple[str, ...]) -> dict[str, Any]:
    if not isinstance(decoded, dict) or any(
        not isinstance(decoded.get(key), str) for key in required
    ):
        raise TypeError
    return cast(dict[str, Any], decoded)


def read_voice_file(path: Path) -> dict[str, Any]:
    """The runtime fields and per-language voice table; voice entries are checked on use."""
    if not path.is_file():
        raise RuntimeError(f"The Piper voice file {path} does not exist")
    try:
        document = strings(json.loads(path.read_text()), RUNTIME_FIELDS)
        voices = document.get("voices")
        if voices is None and "model" in document:
            raise RuntimeError(OLD_FORMAT)
        if not isinstance(voices, dict):
            raise TypeError
    except (TypeError, ValueError) as error:
        raise RuntimeError(f"The Piper voice file {path} is malformed") from error
    return document


def write_voice_file(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w") as file:
            json.dump(document, file, indent=2, ensure_ascii=False)
            file.write("\n")
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
