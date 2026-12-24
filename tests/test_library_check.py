import hashlib
import sqlite3
import sys
from contextlib import closing

import pytest

from phrase_gym.server import main as cli

SERVER = "/home/ubuntu/phrase-gym/data"


@pytest.fixture
def library(tmp_path):
    folder = tmp_path / "library"
    (folder / "references").mkdir(parents=True)
    (folder / "recordings/p1").mkdir(parents=True)
    (folder / "references/p1.wav").write_bytes(b"reference")
    (folder / "recordings/p1/t1").write_bytes(b"take")
    with closing(sqlite3.connect(folder / "phrase-gym.sqlite3")) as connection:
        connection.execute("CREATE TABLE phrases (id TEXT)")
        connection.execute("CREATE TABLE sentences (id TEXT, reference_path TEXT)")
        connection.execute("CREATE TABLE recordings (id TEXT, path TEXT, sha256 TEXT)")
        connection.execute("INSERT INTO phrases VALUES ('p1')")
        connection.execute(f"INSERT INTO sentences VALUES ('s1', '{SERVER}/references/p1.wav')")
        connection.execute(
            "INSERT INTO recordings VALUES ('t1', ?, ?)",
            (f"{SERVER}/recordings/p1/t1", hashlib.sha256(b"take").hexdigest()),
        )
        connection.commit()
    return folder


def check(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "check-library", *map(str, arguments)])
    cli.main()


def test_a_complete_library_passes_wherever_it_was_made(monkeypatch, library, capsys):
    check(monkeypatch, library)
    assert "complete: 1 phrases and 1 recordings" in capsys.readouterr().out


def test_the_current_library_is_checked_by_default(monkeypatch, library, capsys):
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(library))
    check(monkeypatch)
    assert "complete" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["references/p1.wav", "recordings/p1/t1"])
def test_missing_audio_is_reported(monkeypatch, library, name):
    (library / name).unlink()
    with pytest.raises(SystemExit, match=f"1 audio files are missing or damaged, such as {name}"):
        check(monkeypatch, library)


def test_a_recording_with_changed_content_is_reported(monkeypatch, library):
    (library / "recordings/p1/t1").write_bytes(b"tak3")
    with pytest.raises(SystemExit, match="recordings/p1/t1"):
        check(monkeypatch, library)


def test_a_missing_or_damaged_database_is_reported(monkeypatch, library):
    database = library / "phrase-gym.sqlite3"
    database.write_bytes(b"not a database" * 100)
    with pytest.raises(SystemExit, match="cannot be read"):
        check(monkeypatch, library)
    database.unlink()
    with pytest.raises(SystemExit, match="has no Phrase Gym library"):
        check(monkeypatch, library)
