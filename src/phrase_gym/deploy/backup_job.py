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


def snapshot(data: Path, copy: Path) -> list[str]:
    with (
        closing(sqlite3.connect(data / DATABASE_NAME)) as live,
        closing(sqlite3.connect(copy)) as saved,
    ):
        live.backup(saved)
        saved.execute("PRAGMA journal_mode=DELETE")
        if saved.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("The database snapshot is damaged; nothing was uploaded")
        rows = saved.execute("SELECT reference_path FROM phrases UNION SELECT path FROM recordings")
        return [Path(row[0]).relative_to(data).as_posix() for row in rows]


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


def upload_audio(data: Path, workspace: Path, remote: str, audio: list[str]) -> None:
    """Sends only new files: saved audio never changes, and the link to the disk is slow."""
    present = [name for name in audio if (data / name).is_file()]
    listing = workspace / "audio.txt"
    listing.write_text("".join(f"{name}\n" for name in present), encoding="utf-8")
    rclone("copy", "--size-only", "--files-from", str(listing), str(data), remote)


def missing_audio(data: Path, workspace: Path, audio: list[str]) -> list[str]:
    missing = {name for name in audio if not (data / name).is_file()}
    # A phrase deleted during the backup takes its audio along, which a newer snapshot shows.
    return sorted(missing.intersection(snapshot(data, workspace / "recheck"))) if missing else []


def prune(remote: str) -> int:
    names = rclone("lsf", "--files-only", remote).splitlines()
    snapshots = [name for name in names if SNAPSHOT_NAME.match(name)]
    kept = keepers(snapshots)
    for name in snapshots:
        if name not in kept:
            rclone("deletefile", f"{remote}/{name}")
    return len(kept)


def back_up(data: Path, remote: str) -> str:
    name = time.strftime("phrase-gym-%Y-%m-%dT%H%MZ.sqlite3.zst", time.gmtime())
    with tempfile.TemporaryDirectory(prefix="phrase-gym-backup-") as folder:
        workspace = Path(folder)
        database, compressed = workspace / DATABASE_NAME, workspace / name
        audio = snapshot(data, database)
        upload_audio(data, workspace, remote, audio)
        missing = missing_audio(data, workspace, audio)
        if missing:
            raise RuntimeError(f"{len(missing)} audio files are missing, such as {missing[0]}")
        subprocess.run(  # noqa: S603
            ["zstd", "-q", "-10", str(database), "-o", str(compressed)],  # noqa: S607
            check=True,
        )
        # The database goes last, so every snapshot on the disk already has its audio there.
        rclone("copyto", str(compressed), f"{remote}/uploading.partial")
        rclone("moveto", f"{remote}/uploading.partial", f"{remote}/{name}")
    kept = prune(remote)
    return f"Saved {name} and its {len(audio)} audio files; {kept} database snapshots kept"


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
