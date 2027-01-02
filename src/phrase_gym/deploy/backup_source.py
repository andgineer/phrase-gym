from collections.abc import Collection
from pathlib import Path
from typing import Protocol

from phrase_gym.deploy.service import ServiceError


class DamagedBackupError(ServiceError):
    """Another backup may still be good, unlike after a failure to reach the backups."""


def unusable(backup: str, error: Exception, earlier: str | None) -> ServiceError:
    advice = f"Try an earlier one with {earlier}" if earlier else "There is no earlier one"
    return ServiceError(
        f"{backup} cannot be restored: {error}. Nothing on the server was changed. {advice}.",
    )


class BackupSource(Protocol):
    remote: str | None
    dates: list[str]

    def choose(self, date: str | None) -> str: ...

    def fetch_database(self, date: str, database: Path) -> None: ...

    def fetch_audio(self, audio: Collection[str], library: Path) -> None: ...

    def earlier(self, date: str) -> str | None:
        """The option that restores the next older backup."""
        ...
