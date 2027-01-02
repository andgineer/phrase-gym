import shutil
import subprocess
from collections.abc import Collection
from pathlib import Path

from phrase_gym.deploy.backup_job import SNAPSHOT_NAME
from phrase_gym.deploy.backup_source import DamagedBackupError
from phrase_gym.deploy.service import ServiceError

DATE_LENGTH = len("2027-01-31")
STAMP_LENGTH = len("2027-01-31T0220")


def required_tool(name: str) -> str:
    program = shutil.which(name)
    if not program:
        raise ServiceError(
            f"Reading a backup from the cloud disk needs {name} on this computer. Install it, or "
            "name a downloaded backup archive with --from.",
        )
    return program


def rclone(*arguments: str, stdout: int | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        [required_tool("rclone"), *arguments],
        stdout=stdout,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        raise ServiceError("rclone could not read the cloud disk; see above.")
    return result.stdout or ""


def dated_snapshots(names: list[str]) -> dict[str, str]:
    """Newest first; only the last snapshot of a day goes by its date alone."""
    dated: dict[str, str] = {}
    for name in sorted(filter(SNAPSHOT_NAME.match, names), reverse=True):
        stamp = name.removeprefix("phrase-gym-")[:STAMP_LENGTH]
        day = stamp[:DATE_LENGTH]
        dated[stamp if day in dated else day] = name
    return dated


class CloudBackup:
    """Only reads the folder, because it may be the last copy of the library."""

    def __init__(self, remote: str):
        self.remote: str | None = remote
        self.folder = remote.rstrip("/")
        for tool in ("rclone", "zstd"):
            required_tool(tool)
        listing = rclone("lsf", "--files-only", remote, stdout=subprocess.PIPE)
        self.snapshots = dated_snapshots(listing.splitlines())
        self.dates = list(self.snapshots)
        if not self.dates:
            raise ServiceError(
                f"{remote} has no backups. Name another cloud folder or a downloaded backup "
                "archive with --from.",
            )

    def choose(self, date: str | None) -> str:
        if date is None:
            return self.dates[0]
        for found, name in self.snapshots.items():
            if date == found or name.startswith(f"phrase-gym-{date}Z"):
                return found
        raise ServiceError(
            f"{self.remote} has no backup of {date}. Available dates: {', '.join(self.dates)}",
        )

    def fetch_database(self, date: str, database: Path) -> None:
        compressed = database.with_suffix(".zst")
        rclone("copyto", f"{self.folder}/{self.snapshots[date]}", str(compressed))
        command = [required_tool("zstd"), "-q", "-d", str(compressed), "-o", str(database)]
        if subprocess.run(command, check=False).returncode:  # noqa: S603
            raise DamagedBackupError("its database copy cannot be unpacked")
        compressed.unlink()

    def fetch_audio(self, audio: Collection[str], library: Path) -> None:
        if not audio:
            return
        listing = library.with_name("audio.txt")
        # Windows line endings would become part of the names.
        listing.write_bytes("".join(f"{name}\n" for name in sorted(audio)).encode())
        print(f"Downloading {len(audio)} audio files; this can take several minutes", flush=True)
        progress = ("--stats", "30s", "--stats-one-line", "--stats-log-level", "NOTICE")
        # A file that is not there is skipped silently; the library check finds it missing.
        rclone("copy", *progress, "--files-from", str(listing), self.folder, str(library))

    def earlier(self, date: str) -> str | None:
        older = self.dates[self.dates.index(date) + 1 :]
        return f"--date {older[0]}" if older else None
