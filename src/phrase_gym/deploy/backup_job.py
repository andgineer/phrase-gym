#!/usr/bin/env python3
"""Runs on the server under its own Python, so it needs only 3.10 and the standard library."""

import argparse
import datetime as dt
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

DATABASE_NAME = "phrase-gym.sqlite3"
SNAPSHOT_NAME = re.compile(r"^phrase-gym-(\d{4}-\d{2}-\d{2})T\d{4}Z\.sqlite3\.zst$")
DAILY, WEEKLY, MONTHLY = 7, 4, 12


def audio_of(connection: sqlite3.Connection, data: Path) -> set[str]:
    rows = connection.execute(
        "SELECT reference_path FROM sentences UNION SELECT path FROM recordings",
    )
    return {Path(row[0]).relative_to(data).as_posix() for row in rows}


def snapshot(data: Path, copy: Path) -> set[str]:
    with (
        closing(sqlite3.connect(data / DATABASE_NAME)) as live,
        closing(sqlite3.connect(copy)) as saved,
    ):
        live.backup(saved)
        saved.execute("PRAGMA journal_mode=DELETE")
        if saved.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("The database snapshot is damaged; nothing was uploaded")
        return audio_of(saved, data)


def keepers(names: list[str]) -> set[str]:
    """The last snapshot of every year is kept forever."""
    dated = []
    for name in sorted(names):
        match = SNAPSHOT_NAME.match(name)
        if match:
            dated.append((dt.date.fromisoformat(match[1]), name))
    weeks = {day.isocalendar()[:2]: name for day, name in dated}
    months = {(day.year, day.month): name for day, name in dated}
    years = {day.year: name for day, name in dated}
    days = dict(dated)
    return {
        *[days[key] for key in sorted(days)[-DAILY:]],
        *[weeks[key] for key in sorted(weeks)[-WEEKLY:]],
        *[months[key] for key in sorted(months)[-MONTHLY:]],
        *years.values(),
    }


def rclone(*arguments: str) -> str:
    return subprocess.run(  # noqa: S603
        ["rclone", *arguments],  # noqa: S607
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    ).stdout


def saved_snapshots(remote: str) -> list[str]:
    names = rclone("lsf", "--files-only", remote).splitlines()
    return sorted(name for name in names if SNAPSHOT_NAME.match(name))


def zstd(*arguments: str) -> None:
    subprocess.run(["zstd", "-q", *arguments], check=True)  # noqa: S603, S607


def audio_on_disk(data: Path, workspace: Path, remote: str) -> set[str]:
    """Yandex limits requests, so the last snapshot tells what is there instead of the disk."""
    snapshots = saved_snapshots(remote)
    if not snapshots:
        return set()
    compressed, database = workspace / "previous.zst", workspace / "previous"
    try:
        rclone("copyto", f"{remote}/{snapshots[-1]}", str(compressed))
        zstd("-d", str(compressed), "-o", str(database))
        with closing(sqlite3.connect(database)) as connection:
            return audio_of(connection, data)
    except (sqlite3.Error, subprocess.CalledProcessError, ValueError) as error:
        print(f"Checking every audio file, because {snapshots[-1]} cannot be read: {error}")
        return set()


def upload_audio(data: Path, workspace: Path, remote: str, audio: set[str]) -> None:
    if audio:
        listing = workspace / "audio.txt"
        listing.write_text("".join(f"{name}\n" for name in sorted(audio)), encoding="utf-8")
        rclone("copy", "--size-only", "--files-from", str(listing), str(data), remote)


def missing_audio(data: Path, audio: set[str]) -> list[str]:
    return sorted(name for name in audio if not (data / name).is_file())


def save_audio(data: Path, workspace: Path, remote: str) -> str:
    uploaded = audio_on_disk(data, workspace, remote)
    database = workspace / DATABASE_NAME
    missing: list[str] = []
    # A phrase deleted during the upload takes its audio along; a new snapshot omits both.
    for _ in range(2):
        database.unlink(missing_ok=True)
        audio = snapshot(data, database)
        new = audio - uploaded
        missing = missing_audio(data, audio)
        if not missing:
            upload_audio(data, workspace, remote, new)
            missing = missing_audio(data, new)
        if not missing:
            return f"{len(new)} new of {len(audio)} audio files"
    raise RuntimeError(f"{len(missing)} audio files are missing, such as {missing[0]}")


def prune(remote: str) -> int:
    snapshots = saved_snapshots(remote)
    kept = keepers(snapshots)
    for name in snapshots:
        if name not in kept:
            rclone("deletefile", f"{remote}/{name}")
    return len(kept)


def back_up(data: Path, remote: str) -> str:
    name = time.strftime("phrase-gym-%Y-%m-%dT%H%MZ.sqlite3.zst", time.gmtime())
    with tempfile.TemporaryDirectory(prefix="phrase-gym-backup-") as folder:
        workspace = Path(folder)
        saved = save_audio(data, workspace, remote)
        compressed = workspace / name
        zstd("-10", str(workspace / DATABASE_NAME), "-o", str(compressed))
        # The database goes last, so every snapshot on the disk already has its audio there.
        rclone("copyto", str(compressed), f"{remote}/uploading.partial")
        rclone("moveto", f"{remote}/uploading.partial", f"{remote}/{name}")
    kept = prune(remote)
    return f"Saved {name} and {saved}; {kept} database snapshots kept"


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up the Phrase Gym library")
    parser.add_argument("data", type=Path)
    parser.add_argument("remote")
    args = parser.parse_args()
    print(back_up(args.data, args.remote))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        sys.exit(f"phrase-gym backup failed: {error}")
