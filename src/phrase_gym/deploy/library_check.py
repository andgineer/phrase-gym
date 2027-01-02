import argparse
import hashlib
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from phrase_gym.deploy.library_move import RECORDING_DEPTH, REFERENCE_DEPTH, audio_tail
from phrase_gym.deploy.server_unit import DATABASE_NAME
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import library_path


def add_check_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "folder",
        type=Path,
        nargs="?",
        default=Path(os.environ.get("PHRASE_GYM_DATA_DIR") or library_path()),
        help="Data folder with the database and audio (default: %(default)s)",
    )


def damaged_audio(library: Path, connection: sqlite3.Connection) -> list[str]:
    damaged = []
    for (stored,) in connection.execute("SELECT reference_path FROM sentences"):
        tail = audio_tail(stored, REFERENCE_DEPTH)
        path = library / tail
        if not path.is_file() or not path.stat().st_size:
            damaged.append(tail)
    for stored, digest in connection.execute("SELECT path, sha256 FROM recordings"):
        tail = audio_tail(stored, RECORDING_DEPTH)
        path = library / tail
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            damaged.append(tail)
    return damaged


def check_library(args: argparse.Namespace) -> str:
    return checked_library(args.folder.resolve())


def checked_library(library: Path) -> str:
    database = library / DATABASE_NAME
    if not database.is_file():
        raise ServiceError(f"{library} has no Phrase Gym library ({DATABASE_NAME})")
    try:
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ServiceError("The database is damaged")
            phrases = connection.execute("SELECT COUNT(*) FROM phrases").fetchone()[0]
            recordings = connection.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
            damaged = damaged_audio(library, connection)
    except sqlite3.Error as error:
        raise ServiceError(f"{database} cannot be read: {error}") from error
    if damaged:
        raise ServiceError(
            f"{len(damaged)} audio files are missing or damaged, such as {damaged[0]}",
        )
    return f"The library is complete: {phrases} phrases and {recordings} recordings"
