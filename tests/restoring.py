"""A practised library with real nightly backups, and the command that restores them."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from phrase_gym.deploy import server_restore
from phrase_gym.deploy.backup_record import remember_destination
from phrase_gym.deploy.library_move import PATH_COLUMNS, audio_tail
from phrase_gym.deploy.server_unit import DATABASE_NAME


def restore(port, tmp_path, **options):
    defaults = {
        "source": None,
        "date": None,
        "replace_library": False,
        "wheel": None,
        "ref": None,
        "https_port": 8443,
        "port": port,
    }
    args = argparse.Namespace(host="ubuntu@vm", **{**defaults, **options})
    return server_restore.restore_server(args, tmp_path / "laptop-deploy")


def record(tmp_path, remote):
    remember_destination(tmp_path / "laptop-deploy", remote)


def execute(library, statement, *values):
    with closing(sqlite3.connect(Path(library) / DATABASE_NAME)) as connection:
        connection.execute(statement, values)
        connection.commit()


def wait_for_deletion(library, path):
    execute(library, "INSERT INTO cleanup_paths VALUES (?, 'gone', 'now', NULL)", str(path))


def content(library):
    """Every table, with audio paths relative to the library, and every audio file in use."""
    relative = {table: (column, depth) for table, column, depth in PATH_COLUMNS}
    tables, audio = {}, {}
    with closing(sqlite3.connect(Path(library) / DATABASE_NAME)) as connection:
        connection.row_factory = sqlite3.Row
        names = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for (name,) in names:
            rows = [dict(row) for row in connection.execute(f"SELECT * FROM {name}")]
            if name in relative:
                column, depth = relative[name]
                for row in rows:
                    row[column] = audio_tail(row[column], depth)
                    audio[row[column]] = (Path(library) / row[column]).read_bytes()
            tables[name] = sorted(rows, key=repr)
    return tables, audio
