import os
import sys
from pathlib import Path

from platformdirs import user_cache_path, user_data_path

COACH_APP = "io.github.andgineer.Phrase-Gym-Coach"
WORKSPACE_ENV = "PHRASE_GYM_COACH_WORKSPACE"


def coach_data_dir() -> Path:
    return user_data_path(COACH_APP, appauthor=False)


def coach_cache_dir() -> Path:
    return user_cache_path(COACH_APP, appauthor=False)


def coach_models_dir() -> Path:
    return coach_data_dir() / "models"


def coach_workspace() -> Path:
    if configured := os.environ.get(WORKSPACE_ENV):
        return Path(configured)
    return coach_cache_dir()


def runtime_python(root: Path) -> Path:
    return root / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
