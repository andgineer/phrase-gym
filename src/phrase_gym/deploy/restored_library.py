import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from phrase_gym.deploy.backup_source import BackupSource, DamagedBackupError, unusable
from phrase_gym.deploy.library_check import checked_library
from phrase_gym.deploy.library_move import PATH_COLUMNS, audio_tail
from phrase_gym.deploy.live_server import supported_schemas
from phrase_gym.deploy.server_unit import DATABASE_NAME
from phrase_gym.deploy.service import ServiceError


@contextmanager
def damage_reported() -> Iterator[None]:
    try:
        yield
    except (ServiceError, sqlite3.Error) as error:
        raise DamagedBackupError(str(error)) from error


def data_schema(connection: sqlite3.Connection) -> str:
    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise DamagedBackupError("its database is damaged")
    row = connection.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if not row or not row[0].isdigit():
        raise DamagedBackupError("its database does not name its data schema")
    return row[0]


def require_supported(schema: str, wheel: Path | None) -> None:
    supported = supported_schemas(wheel)
    if schema in supported:
        return
    age = "a newer" if int(schema) > max(map(int, supported)) else "an earlier"
    raise ServiceError(
        f"This backup was made by {age} Phrase Gym (data schema {schema}), which this release "
        "cannot open. Nothing on the server was changed. Restore it with the Phrase Gym version "
        "that wrote it.",
    )


def drop_waiting_deletions(connection: sqlite3.Connection) -> None:
    """Only audio in use is restored, so the files of deleted phrases are already gone."""
    connection.execute("DELETE FROM cleanup_paths")
    connection.commit()


def audio_in_use(connection: sqlite3.Connection) -> set[str]:
    return {
        audio_tail(stored, depth)
        for table, column, depth in PATH_COLUMNS
        for (stored,) in connection.execute(f"SELECT {column} FROM {table}")  # noqa: S608
    }


def prepared_audio(database: Path, wheel: Path | None) -> set[str]:
    with closing(sqlite3.connect(database)) as connection:
        with damage_reported():
            schema = data_schema(connection)
        require_supported(schema, wheel)
        with damage_reported():
            drop_waiting_deletions(connection)
            return audio_in_use(connection)


def fetch_library(source: BackupSource, date: str, workspace: Path, wheel: Path | None) -> Path:
    """A complete library folder in the workspace, made from the backup of that date."""
    library = workspace / "library"
    library.mkdir(mode=0o700)
    database = library / DATABASE_NAME
    try:
        source.fetch_database(date, database)
        audio = prepared_audio(database, wheel)
        source.fetch_audio(audio, library)
        with damage_reported():
            print(checked_library(library), flush=True)
    except DamagedBackupError as error:
        raise unusable(f"The backup of {date}", error, source.earlier(date)) from error
    return library
