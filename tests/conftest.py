import shutil
import socket
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach import main
from phrase_gym.deploy import (
    package_choice,
    server_backup,
    server_deploy,
    server_restore,
    server_switch,
)
from phrase_gym.deploy.server_unit import DATABASE_NAME
from phrase_gym.installation import __version__
from phrase_gym.server.app import create_app
from tests.local_server import TAKE, LocalServer
from tests.phrase_packages import Package, lesson, make_package, phrase, publish, upload_take
from tests.practice_client import Practice


@pytest.fixture(autouse=True)
def private_coach_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A test never writes Coach attempts into the learner's real per-user folder."""
    monkeypatch.setenv("PHRASE_GYM_COACH_WORKSPACE", str(tmp_path / "coach-workspace"))
    # The command would otherwise move the learner's real models.
    monkeypatch.setattr(main, "move_cached_models", lambda: None)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PHRASE_GYM_FAKE_TTS", "1")
    with TestClient(create_app()) as running:
        yield running


@pytest.fixture
def package() -> Package:
    return make_package()


@pytest.fixture
def laptop_library(client: TestClient, package: Package, tmp_path: Path) -> tuple[Path, str, str]:
    package["lessons"] = [lesson("unit-1", "Meetings", [phrase(1), phrase(2)])]
    publish(client, package)
    practice = Practice(client)
    card = practice.card()
    recording = str(uuid4())
    assert upload_take(client, card, recording, TAKE).status_code == 200
    practice.rate(card, "not_yet")
    folder = tmp_path / "laptop"
    folder.mkdir()
    for name in ("references", "recordings"):
        shutil.copytree(tmp_path / name, folder / name)
    with (
        closing(sqlite3.connect(tmp_path / DATABASE_NAME)) as live,
        closing(sqlite3.connect(folder / DATABASE_NAME)) as copy,
    ):
        live.backup(copy)
    return folder, card["phrase_id"], recording


@pytest.fixture
def server(monkeypatch, tmp_path):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    # The same version on both sides, because a package file ahead of a release keeps its number.
    found = LocalServer(monkeypatch, tmp_path, port, __version__)
    for module in (server_deploy, server_backup, server_restore):
        monkeypatch.setattr(module, "RemoteHost", lambda destination: found)
    monkeypatch.setattr(package_choice, "source_checkout", lambda: None)
    for module in (package_choice, server_restore):
        monkeypatch.setattr(module, "require_package", lambda args: None)
    for module in (server_deploy, server_switch):
        monkeypatch.setattr(module, "reachable_from_here", lambda install: True)
    found.health()
    yield found
    found.stop()
