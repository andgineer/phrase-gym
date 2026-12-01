import sys
from pathlib import Path

from platformdirs import user_cache_path, user_data_path

COACH_APP = "io.github.andgineer.Phrase-Gym-Coach"


def coach_data_dir() -> Path:
    return user_data_path(COACH_APP, appauthor=False)


def coach_cache_dir() -> Path:
    return user_cache_path(COACH_APP, appauthor=False)


def runtime_python(root: Path) -> Path:
    return root / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
