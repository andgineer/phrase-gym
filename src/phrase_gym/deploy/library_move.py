import hashlib
import io
import shlex
import sqlite3
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import IO

from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME, ServerInstall
from phrase_gym.deploy.service import ServiceError

REFERENCE_DEPTH = 2
RECORDING_DEPTH = 3
PATH_COLUMNS = (
    ("sentences", "reference_path", REFERENCE_DEPTH),
    ("recordings", "path", RECORDING_DEPTH),
)
AUDIO_FOLDERS = {"references", "recordings"}

CHECKSUMS = "SHA256SUMS"

VERIFY = """
import hashlib, os, sqlite3, sys
staging, data, name, checksums = sys.argv[1:]
with open(os.path.join(staging, checksums), encoding="utf-8") as lines:
    for digest, sent in (line.rstrip("\\n").split("  ", 1) for line in lines):
        with open(os.path.join(staging, sent), "rb") as content:
            if hashlib.file_digest(content, "sha256").hexdigest() != digest:
                sys.exit(f"{sent} did not arrive intact")
os.unlink(os.path.join(staging, checksums))
db = sqlite3.connect(os.path.join(staging, name))
if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
    sys.exit("The moved database is damaged")
rows = db.execute(
    "SELECT reference_path, NULL FROM sentences UNION ALL SELECT path, byte_length FROM recordings")
for path, size in rows:
    moved = os.path.join(staging, os.path.relpath(path, data))
    if not os.path.isfile(moved) or size not in (None, os.path.getsize(moved)):
        sys.exit(f"The audio file {path} did not arrive intact")
db.close()
"""

OPEN = """
import sys
from pathlib import Path
from phrase_gym.server.storage import Database, UnsupportedSchemaError
staging, *sent = sys.argv[1:]
try:
    database = Database(Path(staging))
except UnsupportedSchemaError as error:
    sys.exit(f"The new release cannot open the copied library: {error}")
with database.read() as db:
    found = [
        str(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in ("phrases", "sentences", "recordings")
    ]
if found != sent:
    sys.exit(f"The copied library has {found} phrases, sentences and recordings instead of {sent}")
"""


@dataclass(frozen=True)
class MovedLibrary:
    database: Path
    audio: tuple[str, ...]
    phrases: int
    sentences: int
    recordings: int


def audio_tail(stored: str, depth: int) -> str:
    """The part inside the data folder, wherever the library was when the path was stored."""
    # Windows rules split on both separators, so any computer's paths are understood.
    parts = PureWindowsPath(stored).parts[-depth:]
    if len(parts) != depth or parts[0] not in AUDIO_FOLDERS or ".." in parts:
        raise ServiceError(f"The library has an unexpected audio path: {stored}")
    return str(PurePosixPath(*parts))


def relocated(
    connection: sqlite3.Connection,
    library: Path,
    target: str,
) -> Iterator[str]:
    for table, column, depth in PATH_COLUMNS:
        rows = connection.execute(f"SELECT id, {column} FROM {table}").fetchall()  # noqa: S608
        for identity, stored in rows:
            tail = audio_tail(stored, depth)
            if not (library / tail).is_file():
                raise ServiceError(f"An audio file of the library is missing: {library / tail}")
            connection.execute(
                f"UPDATE {table} SET {column}=? WHERE id=?",  # noqa: S608
                (f"{target}/{tail}", identity),
            )
            yield tail


def prepare_library(library: Path, target: str, workspace: Path) -> MovedLibrary:
    """Rewrites a snapshot, so the learner's own folder stays usable as the fallback."""
    source_path = library / DATABASE_NAME
    if not source_path.is_file():
        raise ServiceError(f"{library} has no Phrase Gym library ({DATABASE_NAME}).")
    database = workspace / DATABASE_NAME
    try:
        with (
            closing(sqlite3.connect(f"{source_path.resolve().as_uri()}?mode=ro", uri=True)) as live,
            closing(sqlite3.connect(database)) as copy,
        ):
            live.backup(copy)
            copy.execute("PRAGMA journal_mode=DELETE")
            if copy.execute("SELECT COUNT(*) FROM cleanup_paths").fetchone()[0]:
                raise ServiceError(
                    "Files of deleted phrases still wait for removal. Start Phrase Gym with this "
                    "library, finish the cleanup it reports, then move the library.",
                )
            audio = tuple(relocated(copy, library, target))
            phrases = copy.execute("SELECT COUNT(*) FROM phrases").fetchone()[0]
            sentences = copy.execute("SELECT COUNT(*) FROM sentences").fetchone()[0]
            recordings = copy.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
            copy.commit()
    except sqlite3.Error as error:
        raise ServiceError(f"The library in {library} cannot be read: {error}") from error
    return MovedLibrary(database, audio, phrases, sentences, recordings)


def write_archive(moved: MovedLibrary, library: Path, output: IO[bytes]) -> None:
    def private(entry: tarfile.TarInfo) -> tarfile.TarInfo:
        entry.mode = 0o600
        entry.uid = entry.gid = 0
        entry.uname = entry.gname = ""
        return entry

    with tarfile.open(fileobj=output, mode="w|") as archive:
        checksums = ""
        for name, path in {
            DATABASE_NAME: moved.database,
            **{tail: (library / tail).resolve() for tail in moved.audio},
        }.items():
            archive.add(path, name, filter=private)
            checksums += f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {name}\n"
        entry = private(tarfile.TarInfo(CHECKSUMS))
        content = checksums.encode()
        entry.size = len(content)
        archive.addfile(entry, io.BytesIO(content))


def staging_folder(install: ServerInstall) -> str:
    return f"{install.root}/incoming"


def receive_script(install: ServerInstall) -> str:
    staging = shlex.quote(staging_folder(install))
    return f"""\
umask 077
rm -rf {staging}
mkdir {staging}
tar -xf - -C {staging}
"""


def accept_script(install: ServerInstall, moved: MovedLibrary) -> str:
    staging, data = shlex.quote(staging_folder(install)), shlex.quote(install.data)
    python = shlex.quote(f"{install.release}/bin/python")
    # rmdir removes only an empty folder, so a library already on the server always survives.
    return f"""\
{python} -c {shlex.quote(VERIFY)} {staging} {data} {DATABASE_NAME} {CHECKSUMS}
{python} -c {shlex.quote(OPEN)} {staging} {moved.phrases} {moved.sentences} {moved.recordings}
rmdir {data}
mv {staging} {data}
"""


def require_no_library(host: RemoteHost, install: ServerInstall) -> None:
    data = shlex.quote(install.data)
    if host.capture(f"if [ -d {data} ]; then ls -A {data}; fi").strip():
        raise ServiceError(
            f"{install.data} on the server already has a library, so nothing was moved. "
            "Deploy without --library to upgrade it, or with --switch-library to install "
            "another library beside it.",
        )


def move_library(host: RemoteHost, install: ServerInstall, library: Path) -> str:
    with tempfile.TemporaryDirectory(prefix="phrase-gym-move-") as workspace:
        moved = prepare_library(library, install.data, Path(workspace))
        host.upload(
            receive_script(install),
            lambda output: write_archive(moved, library, output),
        )
    host.run(accept_script(install, moved))
    return f"{moved.phrases} phrases and {moved.recordings} recordings"
