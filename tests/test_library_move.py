import argparse
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.deploy import package_choice, remote_host, server_deploy
from phrase_gym.deploy.library_move import audio_tail, move_library, prepare_library
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME, ServerInstall
from phrase_gym.deploy.service import ServiceError
from phrase_gym.server.app import create_app
from tests.local_server import TAKE, LocalHost

posix = pytest.mark.skipif(sys.platform == "win32", reason="the script runs in the server's bash")


@pytest.fixture
def install(tmp_path):
    found = ServerInstall(
        "ubuntu", str(tmp_path / "vm"), "1.2.3", 8020, "https://vm.example.ts.net:8443"
    )
    Path(found.data).mkdir(parents=True)
    python = Path(found.release) / "bin/python"
    python.parent.mkdir(parents=True)
    # A wrapper, because a bare symbolic link would lose the interpreter's own files.
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    python.chmod(0o755)
    return found


def contents(folder):
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and not path.name.endswith(("-shm", "-wal"))
    }


def rows(path, query):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(query).fetchall()


@posix
def test_a_moved_library_plays_its_audio_and_keeps_its_schedule(
    monkeypatch, tmp_path, laptop_library, install
):
    folder, phrase_id, recording = laptop_library
    before = contents(folder)
    summary = move_library(LocalHost(monkeypatch, tmp_path), install, folder)
    assert summary == "2 phrases and 1 recordings"
    assert contents(folder) == before
    data = Path(install.data)
    schedule = "SELECT id, due_at, last_review, fsrs_json FROM phrases ORDER BY id"
    assert rows(data / DATABASE_NAME, schedule) == rows(folder / DATABASE_NAME, schedule)
    assert not (Path(install.root) / "incoming").exists()
    assert all(path.stat().st_mode & 0o077 == 0 for path in data.rglob("*"))

    shutil.rmtree(folder)
    for name in ("references", "recordings"):
        shutil.rmtree(tmp_path / name)
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(data))
    with TestClient(create_app()) as moved:
        assert moved.get(f"/api/recordings/{recording}/audio").content == TAKE
        [sentence] = moved.get(f"/api/phrases/{phrase_id}").json()["sentences"]
        reference = moved.get(sentence["reference_url"])
        assert reference.status_code == 200
        assert reference.content.startswith(b"RIFF")


@posix
def test_a_library_already_on_the_server_survives(monkeypatch, tmp_path, laptop_library, install):
    kept = Path(install.data) / DATABASE_NAME
    kept.write_bytes(b"server library")
    with pytest.raises(ServiceError):
        move_library(LocalHost(monkeypatch, tmp_path), install, laptop_library[0])
    assert contents(Path(install.data)) == {DATABASE_NAME: b"server library"}


@posix
def test_audio_damaged_on_the_way_never_becomes_the_library(
    monkeypatch, tmp_path, laptop_library, install
):
    folder, _, recording = laptop_library
    (take,) = (folder / "recordings").rglob(recording)
    take.write_bytes(b"cut")
    with pytest.raises(ServiceError):
        move_library(LocalHost(monkeypatch, tmp_path), install, folder)
    assert contents(Path(install.data)) == {}


def test_missing_audio_is_found_before_anything_is_sent(tmp_path, laptop_library):
    folder, _, recording = laptop_library
    (take,) = (folder / "recordings").rglob(recording)
    take.unlink()
    with pytest.raises(ServiceError, match="audio file of the library is missing"):
        prepare_library(folder, "/srv/data", tmp_path)


def test_a_folder_without_a_library_is_refused(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ServiceError, match="has no Phrase Gym library"):
        prepare_library(tmp_path / "empty", "/srv/data", tmp_path)


def test_unfinished_file_removal_is_refused(tmp_path, laptop_library):
    folder, phrase_id, _ = laptop_library
    with closing(sqlite3.connect(folder / DATABASE_NAME)) as connection:
        connection.execute(
            "INSERT INTO cleanup_paths (path, phrase_id, recorded_at) VALUES ('x', ?, 'now')",
            (phrase_id,),
        )
        connection.commit()
    with pytest.raises(ServiceError, match="finish the cleanup"):
        prepare_library(folder, "/srv/data", tmp_path)


@pytest.mark.parametrize(
    "stored",
    [
        "/Users/me/Library/Application Support/phrase-gym/references/a.wav",
        "C:\\Users\\me\\AppData\\Local\\phrase-gym\\references\\a.wav",
    ],
)
def test_paths_from_any_computer_keep_only_the_part_inside_the_library(stored):
    assert audio_tail(stored, 2) == "references/a.wav"


@pytest.mark.parametrize("stored", ["/etc/passwd", "a.wav", "/data/recordings/../a"])
def test_paths_outside_the_audio_folders_are_refused(stored):
    with pytest.raises(ServiceError, match="unexpected audio path"):
        audio_tail(stored, 3)


def test_deploy_refuses_a_second_library_before_any_change(monkeypatch, tmp_path):
    class Occupied:
        def capture(self, script):
            if script.startswith("if [ -f"):
                return ""
            return "phrase-gym.sqlite3\n" if "ls -A" in script else "ubuntu\n/home/ubuntu\n"

    monkeypatch.setattr(server_deploy, "RemoteHost", lambda destination: Occupied())
    monkeypatch.setattr(package_choice, "source_checkout", lambda: None)
    monkeypatch.setattr(package_choice, "__version__", "1.2.3")
    monkeypatch.setattr(server_deploy, "machine_origin", lambda host, port: "https://vm.ts.net")
    monkeypatch.setattr(server_deploy, "check_route", lambda *args: None)
    args = argparse.Namespace(
        host="ubuntu@vm",
        https_port=8443,
        port=8020,
        library=tmp_path,
        wheel=None,
        ref=None,
        switch_library=None,
        rollback=False,
    )
    with pytest.raises(ServiceError, match="already has a library"):
        server_deploy.deploy_server(args)


@posix
def test_a_server_that_stops_reading_is_reported(monkeypatch, tmp_path):
    host = LocalHost(monkeypatch, tmp_path)
    with pytest.raises(ServiceError, match="upload failed"):
        host.upload("exit 1", lambda output: output.write(b"x" * 5_000_000))


def test_a_missing_ssh_program_is_reported(monkeypatch):
    def missing(*args, **options):
        raise FileNotFoundError("ssh")

    monkeypatch.setattr(remote_host.subprocess, "Popen", missing)
    with pytest.raises(ServiceError, match="could not start"):
        RemoteHost("ubuntu@vm").upload("true", lambda output: None)
