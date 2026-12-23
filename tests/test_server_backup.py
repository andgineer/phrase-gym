import argparse
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pytest

from phrase_gym.deploy import backup_job, server_backup
from phrase_gym.deploy.service import ServiceError


def archive_name(day: date) -> str:
    return f"phrase-gym-{day:%Y-%m-%d}T0220Z.tar.zst"


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    (folder / "references").mkdir(parents=True)
    (folder / "recordings/p1").mkdir(parents=True)
    (folder / "references/p1.wav").write_bytes(b"reference")
    (folder / "recordings/p1/t1").write_bytes(b"take")
    with closing(sqlite3.connect(folder / backup_job.DATABASE_NAME)) as connection:
        connection.execute("CREATE TABLE phrases (id TEXT, reference_path TEXT)")
        connection.execute("CREATE TABLE recordings (id TEXT, path TEXT)")
        connection.execute(
            "INSERT INTO phrases VALUES ('p1', ?)", (str(folder / "references/p1.wav"),)
        )
        connection.execute(
            "INSERT INTO recordings VALUES ('t1', ?)", (str(folder / "recordings/p1/t1"),)
        )
        connection.commit()
    return folder


@pytest.fixture
def uncompressed(monkeypatch, tmp_path):
    """Stands in for zstd, which the test computer may lack."""
    script = tmp_path / "copy.py"
    script.write_text(
        "import shutil, sys\nshutil.copyfileobj(sys.stdin.buffer, open(sys.argv[1], 'wb'))\n",
        encoding="utf-8",
    )
    real = subprocess.Popen
    monkeypatch.setattr(
        backup_job.subprocess,
        "Popen",
        lambda command, **options: real([sys.executable, str(script), command[-1]], **options),
    )


def test_an_archive_holds_the_database_and_all_its_audio(tmp_path, data, uncompressed):
    archive = tmp_path / "archive"
    assert backup_job.complete_archive(data, tmp_path, archive) == 2
    with tarfile.open(archive) as saved:
        saved.extractall(tmp_path / "restored", filter="data")
    restored = tmp_path / "restored"
    assert (restored / "references/p1.wav").read_bytes() == b"reference"
    assert (restored / "recordings/p1/t1").read_bytes() == b"take"
    with closing(sqlite3.connect(restored / backup_job.DATABASE_NAME)) as connection:
        assert connection.execute("SELECT id FROM phrases").fetchall() == [("p1",)]


def test_audio_missing_for_a_phrase_that_still_exists_fails_the_backup(
    tmp_path, data, uncompressed
):
    (data / "recordings/p1/t1").unlink()
    with pytest.raises(FileNotFoundError):
        backup_job.complete_archive(data, tmp_path, tmp_path / "archive")


def test_a_phrase_deleted_during_the_backup_does_not_fail_it(
    monkeypatch, tmp_path, data, uncompressed
):
    taken = backup_job.snapshot
    calls = []

    def snapshot_then_delete(folder, copy):
        audio = taken(folder, copy)
        if not calls:
            with closing(sqlite3.connect(folder / backup_job.DATABASE_NAME)) as connection:
                connection.execute("DELETE FROM recordings")
                connection.commit()
            shutil.rmtree(folder / "recordings/p1")
        calls.append(audio)
        return audio

    monkeypatch.setattr(backup_job, "snapshot", snapshot_then_delete)
    assert backup_job.complete_archive(data, tmp_path, tmp_path / "archive") == 1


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
    extra = [f"phrase-gym-2027-06-30T{hour:02}00Z.tar.zst" for hour in range(10, 20)]
    kept = backup_job.keepers([archive_name(day) for day in days] + extra)
    assert {archive_name(day) for day in days[1:]} <= kept


def test_pruning_never_touches_other_files(monkeypatch):
    days = [date(2027, 6, 30) - timedelta(days=offset) for offset in range(40)]
    listing = "\n".join([*(archive_name(day) for day in days), "mine.tar.zst", ""])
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


def test_an_archive_is_named_only_after_its_upload(monkeypatch, tmp_path, data, uncompressed):
    calls = []
    monkeypatch.setattr(backup_job, "rclone", lambda *args: calls.append(args) or "")
    monkeypatch.setattr(sys, "argv", ["phrase-gym-backup", str(data), "yandex:b"])
    backup_job.main()
    (upload, rename, listing) = calls
    assert (upload[0], upload[2]) == ("copyto", "yandex:b/uploading.partial")
    assert rename[:2] == ("moveto", "yandex:b/uploading.partial")
    assert backup_job.ARCHIVE_NAME.match(rename[2].removeprefix("yandex:b/"))
    assert listing[0] == "lsf"


class FakeHost:
    def __init__(self, fail_on=None):
        self.fail_on, self.scripts = fail_on, []

    def capture(self, script):
        return "ubuntu\n/home/ubuntu\n"

    def run(self, script):
        self.scripts.append(script)
        if self.fail_on and self.fail_on in script:
            raise ServiceError("failed")


def install(monkeypatch, host):
    monkeypatch.setattr(server_backup, "RemoteHost", lambda destination: host)
    args = argparse.Namespace(host="ubuntu@vm", remote="yandex:Backup/phrase-gym")
    return server_backup.install_backup(args)


def test_installing_makes_a_first_backup_at_once(monkeypatch):
    host = FakeHost()
    assert "every night to yandex:Backup/phrase-gym" in install(monkeypatch, host)
    check, setup, first = host.scripts
    assert "rclone lsd yandex:" in check
    assert "systemctl enable --quiet --now phrase-gym-backup.timer" in setup
    assert "systemctl start phrase-gym-backup.service" in first


def test_nothing_is_installed_without_access_to_the_disk(monkeypatch):
    host = FakeHost(fail_on="rclone lsd")
    with pytest.raises(ServiceError):
        install(monkeypatch, host)
    assert len(host.scripts) == 1


def test_the_service_backs_up_the_deployed_library():
    unit = server_backup.service_unit("ubuntu", "/home/ubuntu", "yandex:Backup/phrase-gym")
    assert (
        "ExecStart=/usr/local/bin/phrase-gym-backup /home/ubuntu/phrase-gym/data "
        "yandex:Backup/phrase-gym\n"
    ) in unit


def test_the_job_carries_no_package_imports():
    source = Path(backup_job.__file__).read_text(encoding="utf-8")
    assert "phrase_gym." not in source
