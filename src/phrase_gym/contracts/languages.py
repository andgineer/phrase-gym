import json
from importlib.resources import files
from typing import Annotated, Any, Literal

from pydantic import AfterValidator

# Each language Coach can voice with a pinned Piper voice; generate_language_catalog.py builds it.
CATALOG: dict[str, dict[str, Any]] = json.loads(
    files("phrase_gym.contracts").joinpath("learning_languages.json").read_text(encoding="utf-8"),
)
LANGUAGE_NAMES: dict[str, str] = {code: entry["name"] for code, entry in CATALOG.items()}
LEARNING_LANGUAGES: tuple[str, ...] = tuple(LANGUAGE_NAMES)
NativeLanguage = Literal["ru", "en"]


def _learning(code: str) -> str:
    if code not in LANGUAGE_NAMES:
        raise ValueError(f"Phrase Gym has no voice for the language {code!r}")
    return code


def _meaning(code: str) -> str:
    return code if code == "ru" else _learning(code)


LearningLanguage = Annotated[str, AfterValidator(_learning)]
# The meaning layer is in the native language or in the learning language itself.
MeaningLanguage = Annotated[str, AfterValidator(_meaning)]
