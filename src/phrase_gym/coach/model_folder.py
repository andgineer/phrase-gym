import os
import shutil
import sys
from pathlib import Path

from phrase_gym.coach import paths
from phrase_gym.coach.qwen_model import REVISION as QWEN_REVISION
from phrase_gym.coach.styletts_model import REVISION as STYLETTS_REVISION
from phrase_gym.coach.voice_file import (
    configured_voice_file,
    read_voice_file,
    voice_dir,
    write_voice_file,
)

MODEL_FOLDERS = (f"qwen-{QWEN_REVISION}", f"styletts-{STYLETTS_REVISION}")


def move_cached_models() -> None:
    """Move models Coach downloaded into the cache folder, so none is downloaded twice."""
    cached_voices = paths.coach_cache_dir() / "voices"
    try:
        for name in MODEL_FOLDERS:
            _move(paths.coach_cache_dir() / name, paths.coach_models_dir() / name)
        if cached_voices.is_dir():
            for folder in sorted(cached_voices.iterdir()):
                _move(folder, voice_dir() / folder.name)
        _repoint_voices(cached_voices)
    except (OSError, RuntimeError) as error:
        print(f"Coach could not move its downloaded voices: {error}", file=sys.stderr, flush=True)


def _move(source: Path, target: Path) -> None:
    if not source.is_dir() or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Coach is moving {source.name} to {target}.", flush=True)
    # A cache on another disk is copied: an interrupted copy must not look like a finished folder.
    staging = target.with_name(f".{target.name}.moving")
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(source, staging, copy_function=_link_or_copy)
    staging.rename(target)
    shutil.rmtree(source)


def _link_or_copy(source: str, target: str) -> None:
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def _repoint_voices(cached_voices: Path) -> None:
    voice_file = configured_voice_file()
    if not voice_file.is_file():
        return
    document = read_voice_file(voice_file)
    changed = False
    for entry in document["voices"].values():
        if not isinstance(entry, dict):
            continue
        for field in ("model", "config"):
            current = Path(str(entry.get(field, "")))
            if current.is_relative_to(cached_voices) and not current.exists():
                moved = voice_dir() / current.relative_to(cached_voices)
                if moved.is_file():
                    entry[field] = str(moved)
                    changed = True
    if changed:
        write_voice_file(voice_file, document)
