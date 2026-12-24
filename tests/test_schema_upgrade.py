import sqlite3
import stat
import sys
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server import schema_upgrade, storage
from phrase_gym.server.schema_upgrade import STEPS, statements
from phrase_gym.server.settings_store import read_settings
from phrase_gym.server.storage import Database
from tests.phrase_packages import Package, publish

NEXT = max(STEPS) + 1
CURRENT = str(max(STEPS))


def version(connection: sqlite3.Connection) -> str:
    return connection.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]


def table_names(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}


def learner_rows(connection: sqlite3.Connection) -> list[tuple[object, ...]]:
    return [
        tuple(row)
        for table in ("phrases", "sentences")
        for row in connection.execute(f"SELECT id FROM {table} ORDER BY id")
    ]


def next_release(monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    """Pretend a later release added one more schema step."""
    monkeypatch.setitem(STEPS, NEXT, script)
    for module in (schema_upgrade, storage):
        monkeypatch.setattr(module, "SCHEMA_VERSION", str(NEXT))
    monkeypatch.setattr(storage, "UPGRADABLE_VERSIONS", {CURRENT, str(NEXT)})


def test_a_later_step_upgrades_the_library_after_saving_a_copy(
    client: TestClient,
    package: Package,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    publish(client, package)
    with Database(tmp_path).read() as connection:
        before = learner_rows(connection)
    capsys.readouterr()
    next_release(monkeypatch, "CREATE TABLE later_feature (id TEXT);")
    with Database(tmp_path).read() as connection:
        assert version(connection) == str(NEXT)
        assert "later_feature" in table_names(connection)
        assert learner_rows(connection) == before
    [backup] = tmp_path.glob(f"phrase-gym-schema-{CURRENT}-*.sqlite3")
    assert capsys.readouterr().out == (
        f"Upgraded the Phrase Gym database from schema {CURRENT} to {NEXT}; "
        f"the previous version is saved as {backup}\n"
    )
    if sys.platform != "win32":
        # Windows files have no owner-only permission bits; the server targets macOS and Linux.
        assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert not list(tmp_path.glob("phrase-gym-schema-*.sqlite3-*"))
    with closing(sqlite3.connect(backup)) as copy:
        assert version(copy) == CURRENT
        assert learner_rows(copy) == before
        assert "later_feature" not in table_names(copy)
    Database(tmp_path)
    assert len(list(tmp_path.glob("phrase-gym-schema-*.sqlite3"))) == 1
    assert capsys.readouterr().out == ""


def test_failed_upgrade_step_leaves_the_database_at_its_old_version(
    client: TestClient, package: Package, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(client, package)
    with Database(tmp_path).read() as connection:
        before = learner_rows(connection)
    next_release(
        monkeypatch,
        "CREATE TABLE later_feature (id TEXT);"
        "INSERT INTO import_notices VALUES ('missing-column');",
    )
    with pytest.raises(sqlite3.OperationalError):
        Database(tmp_path)
    monkeypatch.undo()
    with Database(tmp_path).read() as connection:
        assert version(connection) == CURRENT
        assert "later_feature" not in table_names(connection)
        assert learner_rows(connection) == before


def test_fresh_database_is_built_from_every_step_without_a_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with Database(tmp_path / "fresh").read() as connection:
        assert version(connection) == schema_upgrade.SCHEMA_VERSION
        assert {"imports", "phrases", "sentences", "import_notices"} <= table_names(connection)
        settings = read_settings(connection)
        assert (settings.daily_due_limit, settings.daily_new_limit) == (20, 5)
        assert (settings.native_language, settings.learning_timezone) == ("ru", "Europe/Belgrade")
    assert not list((tmp_path / "fresh").glob("phrase-gym-schema-*"))
    assert capsys.readouterr().out == ""


def test_statements_keep_semicolons_inside_literals() -> None:
    script = "INSERT INTO t VALUES ('a;b');\n\nCREATE TABLE u (x);\n"
    assert [part.strip() for part in statements(script)] == [
        "INSERT INTO t VALUES ('a;b');",
        "CREATE TABLE u (x);",
    ]
