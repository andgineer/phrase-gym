import gzip
import re
import shutil
import tarfile
import zlib
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from phrase_gym.deploy.backup_source import DamagedBackupError, unusable
from phrase_gym.deploy.server_unit import DATABASE_NAME
from phrase_gym.deploy.service import ServiceError

DATED_NAME = re.compile(r"^(?P<library>.+_)(?P<date>\d{4}-\d{2}-\d{2})(?P<suffix>\.tar\.gz)$")


@contextmanager
def readable(path: Path) -> Iterator[tarfile.TarFile]:
    try:
        with tarfile.open(path) as archive:
            yield archive
    except (tarfile.TarError, gzip.BadGzipFile, zlib.error, EOFError) as error:
        raise DamagedBackupError(f"the archive cannot be read: {error}") from error
    except OSError as error:
        raise ServiceError(f"{path} could not be unpacked: {error}") from error


class ArchiveBackup:
    """A database with its audio folders, packed like the morning copy of the nightly backup."""

    def __init__(self, path: Path):
        self.remote: str | None = None
        self.path = path
        try:
            self.dates = [self._snapshot_date()]
        except DamagedBackupError as error:
            raise unusable(str(path), error, self.earlier("")) from error

    def _snapshot_date(self) -> str:
        with readable(self.path) as archive:
            for entry in archive:
                if PurePosixPath(entry.name) == PurePosixPath(DATABASE_NAME):
                    # The database keeps the time of its snapshot; the archive is packed later.
                    made = datetime.fromtimestamp(entry.mtime, timezone.utc)  # noqa: UP017
                    return f"{made:%Y-%m-%d}"
        raise ServiceError(f"{self.path} has no Phrase Gym library ({DATABASE_NAME}).")

    def choose(self, date: str | None) -> str:
        if date not in (None, *self.dates):
            raise ServiceError(f"{self.path} holds only the backup of {self.dates[0]}.")
        return self.dates[0]

    def fetch_database(self, date: str, database: Path) -> None:  # noqa: ARG002
        self._extract({DATABASE_NAME}, database.parent)

    def fetch_audio(self, audio: Collection[str], library: Path) -> None:
        self._extract(set(audio), library)

    def _extract(self, wanted: set[str], library: Path) -> None:
        # Only expected names are written, so no entry can land outside the folder.
        with readable(self.path) as archive:
            for entry in archive:
                name = PurePosixPath(entry.name).as_posix()
                content = archive.extractfile(entry) if entry.isfile() else None
                if content is None or name not in wanted:
                    continue
                target = library / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with content, target.open("wb") as output:
                    shutil.copyfileobj(content, output)

    def earlier(self, date: str) -> str | None:  # noqa: ARG002
        this = DATED_NAME.match(self.path.name)
        if not this:
            return None
        found = [DATED_NAME.match(path.name) for path in self.path.parent.iterdir()]
        older = [
            other["date"]
            for other in found
            if other and other["library"] == this["library"] and other["date"] < this["date"]
        ]
        if not older:
            return None
        name = f"{this['library']}{max(older)}{this['suffix']}"
        return f'--from "{self.path.with_name(name)}"'
