import json
import sqlite3
from typing import Any, get_args

from phrase_gym.contracts.coach_contracts import CoachProvider, CoachSpeechBackend
from phrase_gym.contracts.languages import LEARNING_LANGUAGES, LearningLanguage
from phrase_gym.server.contracts import TRANSLATION_DEFAULTS, Settings

# A stored document lacks settings added after it was saved and may keep retired ones.
DEFAULTS = {
    "return_pace": "balanced",
    "weekly_target": None,
    "weekly_target_paused": False,
    "coach_provider": "autodetect",
}
# The line the learner had before choosing languages.
SHOWN_LANGUAGES = "shown_languages"
SHOWN_DEFAULT: list[LearningLanguage] = ["en", "de"]


def _document(connection: sqlite3.Connection) -> dict[str, Any]:
    row = connection.execute("SELECT document FROM settings WHERE id=1").fetchone()
    return json.loads(row[0])


def read_settings(connection: sqlite3.Connection) -> Settings:
    stored = _document(connection)
    known = {key: value for key, value in stored.items() if key in Settings.model_fields}
    translation = {
        language: choice
        for language, choice in (known.get("translation") or {}).items()
        if language in LEARNING_LANGUAGES and isinstance(choice, bool)
    }
    # Every language has its choice, so a language added later shows its default.
    defaults = {
        language: TRANSLATION_DEFAULTS.get(language, True) for language in LEARNING_LANGUAGES
    }
    known["translation"] = defaults | translation
    # A backend saved by a later version reads as the default.
    for key, choices in (
        ("coach_provider", CoachProvider),
        ("coach_speech_backend", CoachSpeechBackend),
    ):
        if known.get(key) not in get_args(choices):
            known.pop(key, None)
    return Settings.model_validate(DEFAULTS | known)


def write_settings(connection: sqlite3.Connection, settings: Settings) -> None:
    document = settings.model_dump(mode="json")
    shown = _document(connection).get(SHOWN_LANGUAGES)
    if shown is not None:
        document[SHOWN_LANGUAGES] = shown
    connection.execute("UPDATE settings SET document=? WHERE id=1", (json.dumps(document),))


def read_shown_languages(connection: sqlite3.Connection) -> list[LearningLanguage]:
    stored = _document(connection).get(SHOWN_LANGUAGES)
    if not isinstance(stored, list):
        return list(SHOWN_DEFAULT)
    # A language saved by a later version is not supported here.
    shown = [language for language in LEARNING_LANGUAGES if language in stored]
    shown.sort(key=stored.index)
    return shown or list(SHOWN_DEFAULT)


def write_shown_languages(connection: sqlite3.Connection, shown: list[LearningLanguage]) -> None:
    connection.execute(
        "UPDATE settings SET document=json_set(document, '$.shown_languages', json(?)) WHERE id=1",
        (json.dumps(shown),),
    )
