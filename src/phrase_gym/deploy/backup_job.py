#!/usr/bin/env python3
"""Runs on the server under its own Python, so it needs only 3.10 and the standard library."""

import argparse
import datetime as dt
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import closing
from pathlib import Path

DATABASE_NAME = "phrase-gym.sqlite3"
ARCHIVE_NAME = re.compile(r"^phrase-gym-(\d{4}-\d{2}-\d{2})T\d{4}Z\.tar\.zst$")
DAILY, WEEKLY, MONTHLY = 7, 4, 12


def snapshot(data: Path, copy: Path) -> list[Path]:
    with (
        closing(sqlite3.connect(data / DATABASE_NAME)) as live,
        closing(sqlite3.connect(copy)) as saved,
    ):
        live.backup(saved)
        saved.execute("PRAGMA journal_mode=DELETE")
        if saved.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("The database snapshot is damaged; nothing was uploaded")
        rows = saved.execute("SELECT reference_path FROM phrases UNION SELECT path FROM recordings")
        return [Path(row[0]) for row in rows]


def write_archive(data: Path, workspace: Path, archive: Path) -> int:
    database = workspace / DATABASE_NAME
    database.unlink(missing_ok=True)
    audio = snapshot(data, database)
    command = ["zstd", "-q", "-f", "-3", "-o", str(archive)]
    with (
        subprocess.Popen(command, stdin=subprocess.PIPE) as compressor,  # noqa: S603
        tarfile.open(fileobj=compressor.stdin, mode="w|") as output,
    ):
        output.add(database, DATABASE_NAME)
        for path in audio:
            output.add(path, str(path.relative_to(data)))
    if compressor.returncode:
        raise RuntimeError("zstd could not compress the archive")
    return len(audio)


def complete_archive(data: Path, workspace: Path, archive: Path) -> int:
    try:
        return write_archive(data, workspace, archive)
    except FileNotFoundError:
        # A phrase deleted after the snapshot takes its audio along; a new snapshot omits both.
        return write_archive(data, workspace, archive)


def keepers(names: list[str]) -> set[str]:
    """The last archive of every year is kept forever."""
    dated = []
    for name in sorted(names):
        match = ARCHIVE_NAME.match(name)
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
        ["rclone", "--timeout", "30m", *arguments],  # noqa: S607
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    ).stdout


def prune(remote: str) -> int:
    names = rclone("lsf", "--files-only", remote).splitlines()
    archives = [name for name in names if ARCHIVE_NAME.match(name)]
    kept = keepers(archives)
    for name in archives:
        if name not in kept:
            rclone("deletefile", f"{remote}/{name}")
    return len(kept)


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up the Phrase Gym library")
    parser.add_argument("data", type=Path)
    parser.add_argument("remote")
    args = parser.parse_args()
    name = time.strftime("phrase-gym-%Y-%m-%dT%H%MZ.tar.zst", time.gmtime())
    with tempfile.TemporaryDirectory(prefix="phrase-gym-backup-") as folder:
        archive = Path(folder) / name
        files = complete_archive(args.data, Path(folder), archive)
        size = archive.stat().st_size
        # Readers match the final name only, so they never pick up a half-uploaded archive.
        rclone("copyto", str(archive), f"{args.remote}/uploading.partial")
        rclone("moveto", f"{args.remote}/uploading.partial", f"{args.remote}/{name}")
    kept = prune(args.remote)
    print(
        f"Uploaded {name}: database and {files} audio files, {size:,} bytes; {kept} archives kept",
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        sys.exit(f"phrase-gym backup failed: {error}")
