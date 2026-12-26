import argparse
import shutil
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pytest

from phrase_gym.deploy import backup_job, server_backup
from phrase_gym.deploy.server_unit import ServerInstall, parse_unit
from phrase_gym.deploy.service import ServiceError
from tests.local_server import RELEASED_UNITS


def archive_name(day: date) -> str:
    return f"phrase-gym-{day:%Y-%m-%d}T0220Z.sqlite3.zst"


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    (folder / "references").mkdir(parents=True)
    (folder / "recordings/p1").mkdir(parents=True)
    (folder / "references/p1.wav").write_bytes(b"reference")
    (folder / "recordings/p1/t1").write_bytes(b"take")
    with closing(sqlite3.connect(folder / backup_job.DATABASE_NAME)) as connection:
        connection.execute("CREATE TABLE sentences (id TEXT, reference_path TEXT)")
        connection.execute("CREATE TABLE recordings (id TEXT, path TEXT)")
        connection.execute(
            "INSERT INTO sentences VALUES ('s1', ?)", (str(folder / "references/p1.wav"),)
        )
        connection.execute(
            "INSERT INTO recordings VALUES ('t1', ?)", (str(folder / "recordings/p1/t1"),)
        )
        connection.commit()
    return folder


class Disk:
    """Acts as rclone and zstd on a local folder and records the order of the changes."""

    def __init__(self, folder, on_copy=lambda: None):
        self.folder, self.on_copy = folder, on_copy
        self.changes, self.asked = [], []
        folder.mkdir()

    def rclone(self, command, *arguments):
        if command == "copy":
            data, listing = Path(arguments[3]), Path(arguments[2])
            self.asked.append(listing.read_text(encoding="utf-8").splitlines())
            for name in listing.read_text(encoding="utf-8").splitlines():
                target = self.folder / name
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(data / name, target)
                    self.changes.append(name)
            self.on_copy()
        elif command == "copyto" and arguments[0].startswith("remote:"):
            shutil.copy(self.folder / Path(arguments[0]).name, arguments[1])
        elif command == "copyto":
            shutil.copy(arguments[0], self.folder / Path(arguments[1]).name)
            self.changes.append(Path(arguments[1]).name)
        elif command == "moveto":
            name = Path(arguments[1]).name
            (self.folder / Path(arguments[0]).name).replace(self.folder / name)
            self.changes.append(name)
        elif command == "lsf":
            return "".join(f"{path.name}\n" for path in self.folder.iterdir() if path.is_file())
        return ""


def fake_zstd(command, check):
    shutil.copy(command[3], command[5])


@pytest.fixture
def disk(monkeypatch, tmp_path):
    found = Disk(tmp_path / "disk")
    monkeypatch.setattr(backup_job, "rclone", found.rclone)
    monkeypatch.setattr(backup_job.subprocess, "run", fake_zstd)
    return found


def delete_take(data, *, from_library):
    if from_library:
        with closing(sqlite3.connect(data / backup_job.DATABASE_NAME)) as connection:
            connection.execute("DELETE FROM recordings")
            connection.commit()
    (data / "recordings/p1/t1").unlink()


def test_a_backup_holds_the_audio_before_the_database_that_needs_it(data, disk):
    assert "2 new of 2 audio files" in backup_job.back_up(data, "remote:b")
    assert set(disk.changes[:2]) == {"references/p1.wav", "recordings/p1/t1"}
    assert disk.changes[2] == "uploading.partial"
    snapshot = disk.changes[3]
    assert backup_job.SNAPSHOT_NAME.match(snapshot)
    assert (disk.folder / "recordings/p1/t1").read_bytes() == b"take"
    with closing(sqlite3.connect(disk.folder / snapshot)) as connection:
        assert connection.execute("SELECT id FROM sentences").fetchall() == [("s1",)]


def add_take(data, name):
    (data / "recordings/p1" / name).write_bytes(b"another take")
    with closing(sqlite3.connect(data / backup_job.DATABASE_NAME)) as connection:
        connection.execute(
            "INSERT INTO recordings VALUES (?, ?)", (name, str(data / "recordings/p1" / name))
        )
        connection.commit()


def test_the_disk_is_asked_only_about_audio_newer_than_the_last_snapshot(data, disk):
    backup_job.back_up(data, "remote:b")
    disk.asked.clear()
    assert "0 new of 2" in backup_job.back_up(data, "remote:b")
    assert not disk.asked
    add_take(data, "t2")
    assert "1 new of 3" in backup_job.back_up(data, "remote:b")
    assert disk.asked == [["recordings/p1/t2"]]


def test_an_unreadable_last_snapshot_makes_the_backup_check_every_file(data, disk):
    (disk.folder / archive_name(date(2026, 1, 1))).write_bytes(b"not a database" * 100)
    backup_job.back_up(data, "remote:b")
    assert disk.asked == [["recordings/p1/t1", "references/p1.wav"]]


def test_missing_audio_fails_the_backup_without_a_new_snapshot(data, disk):
    delete_take(data, from_library=False)
    with pytest.raises(RuntimeError, match="recordings/p1/t1"):
        backup_job.back_up(data, "remote:b")
    assert not disk.changes


def test_a_recording_deleted_during_the_backup_is_left_out_of_its_snapshot(data, disk):
    def delete_once():
        disk.on_copy = lambda: None
        delete_take(data, from_library=True)

    disk.on_copy = delete_once
    assert "1 new of 1 audio files" in backup_job.back_up(data, "remote:b")
    with closing(sqlite3.connect(disk.folder / disk.changes[-1])) as connection:
        assert not connection.execute("SELECT id FROM recordings").fetchall()


def test_retention_keeps_recent_weekly_monthly_and_yearly_archives():
    last = date(2027, 6, 30)
    days = [last - timedelta(days=offset) for offset in range(900)]
    kept = backup_job.keepers([archive_name(day) for day in days] + ["notes.txt"])
    assert {archive_name(day) for day in days[:7]} <= kept
    assert archive_name(date(2025, 12, 31)) in kept
    assert archive_name(date(2026, 7, 31)) in kept
    assert archive_name(date(2026, 6, 30)) not in kept
    assert len(kept) < 27
    assert "notes.txt" not in kept


def test_manual_backups_do_not_shorten_the_daily_history():
    days = [date(2027, 6, 30) - timedelta(days=offset) for offset in range(7)]
    extra = [f"phrase-gym-2027-06-30T{hour:02}00Z.sqlite3.zst" for hour in range(10, 20)]
    kept = backup_job.keepers([archive_name(day) for day in days] + extra)
    assert {archive_name(day) for day in days[1:]} <= kept


def test_pruning_never_touches_other_files(monkeypatch):
    days = [date(2027, 6, 30) - timedelta(days=offset) for offset in range(40)]
    listing = "\n".join([*(archive_name(day) for day in days), "mine.sqlite3.zst", ""])
    deleted = []

    def rclone(*arguments):
        if arguments[0] == "lsf":
            return listing
        deleted.append(arguments)
        return ""

    monkeypatch.setattr(backup_job, "rclone", rclone)
    backup_job.prune("yandex:Backup/phrase-gym")
    assert deleted
    assert all(
        command == "deletefile" and path.startswith("yandex:Backup/phrase-gym/phrase-gym-")
        for command, path in deleted
    )


LIVE = ServerInstall("ubuntu", "/home/ubuntu", "0.9.1", 8020, "https://vm.example.ts.net:8443")


class FakeHost:
    def __init__(self, fail_on=None):
        self.fail_on, self.scripts = fail_on, []

    def capture(self, script):
        for unit in RELEASED_UNITS.iterdir():
            if f"/{unit.name}" in script and "previous" not in script:
                return unit.read_text(encoding="utf-8")
        return ""

    def run(self, script):
        self.scripts.append(script)
        if self.fail_on and self.fail_on in script:
            raise ServiceError("failed")


def test_the_units_of_the_deployed_release_are_understood():
    unit = (RELEASED_UNITS / "phrase-gym.service").read_text(encoding="utf-8")
    assert parse_unit(unit) == LIVE
    assert (LIVE.folder, LIVE.data) == ("phrase-gym", "/home/ubuntu/phrase-gym/data")
    assert server_backup.nightly_destination(FakeHost(), LIVE) == "yandex:Backup/phrase-gym"


def install(monkeypatch, tmp_path, host):
    monkeypatch.setattr(server_backup, "RemoteHost", lambda destination: host)
    args = argparse.Namespace(host="ubuntu@vm", remote=None)
    return server_backup.install_backup(args, tmp_path)


def test_installing_makes_a_first_backup_at_once(monkeypatch, tmp_path):
    host = FakeHost()
    assert "every night to yandex:Backup/phrase-gym" in install(monkeypatch, tmp_path, host)
    check, setup, first = host.scripts
    assert "rclone lsd yandex:" in check
    assert "systemctl enable --quiet --now phrase-gym-backup.timer" in setup
    assert "systemctl start phrase-gym-backup.service" in first
    remembered = (tmp_path / "backup-destination").read_text(encoding="utf-8")
    assert remembered == "yandex:Backup/phrase-gym\n"


def test_nothing_is_installed_without_access_to_the_disk(monkeypatch, tmp_path):
    host = FakeHost(fail_on="rclone lsd")
    with pytest.raises(ServiceError):
        install(monkeypatch, tmp_path, host)
    assert len(host.scripts) == 1


def test_the_service_backs_up_the_deployed_library():
    unit = server_backup.service_unit(LIVE, "yandex:Backup/phrase-gym")
    assert (
        "ExecStart=/usr/local/bin/phrase-gym-backup /home/ubuntu/phrase-gym/data "
        "yandex:Backup/phrase-gym\n"
    ) in unit


def test_the_job_carries_no_package_imports():
    source = Path(backup_job.__file__).read_text(encoding="utf-8")
    assert "phrase_gym." not in source
