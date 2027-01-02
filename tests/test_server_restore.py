import json
import shutil
import sys
import tarfile
import urllib.request
import zlib
from pathlib import Path

import pytest

from phrase_gym.deploy import restored_server, server_release
from phrase_gym.deploy.server_backup import SCRIPT_PATH, SERVICE_PATH, TIMER_PATH
from phrase_gym.deploy.server_unit import DATABASE_NAME, UNIT_PATH
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import __version__
from phrase_gym.server.schema_upgrade import STEPS
from tests.cloud_disk import SOURCE
from tests.local_server import (
    OLD_REMOTE,
    TAKE,
    files_below,
    installations,
    live,
    remembered,
    system_files,
)
from tests.practice_client import Practice
from tests.restoring import content, execute, record, restore, wait_for_deletion
from tests.test_schema_upgrade import FIRST_BANK, library_at
from tests.test_server_switch import back_up, deploy

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the scripts run in the server's bash"
)


@pytest.fixture
def library(client, laptop_library, server, tmp_path):
    """Practised for a day, with two nightly backups; the newer one knows one more phrase."""
    settings = client.get("/api/settings").json()
    settings["weekly_target"] = 3
    assert client.patch("/api/settings", json=settings).status_code == 200
    server.cloud.back_up(tmp_path, "2027-01-01T0220")
    practice = Practice(client)
    practice.later(days=1)
    recall = practice.reach_recall()
    practice.reveal(recall)
    practice.finish(recall, "got_it")
    server.cloud.back_up(tmp_path, "2027-01-02T0224")
    record(tmp_path, SOURCE)
    server.cloud.log.write_text("", encoding="utf-8")
    return tmp_path


def source_writes(server):
    """Changes of the restored folder; reading commands name it only as their source."""
    reading = {"lsf", "lsd"}
    return [
        words
        for words in server.cloud.commands()
        if words[0] not in reading and words[-1].startswith(SOURCE)
    ]


def test_a_nightly_backup_brings_everything_to_an_empty_server(
    server, library, laptop_library, tmp_path, capfd
):
    original, source = content(library), files_below(server.cloud.folder())
    tables, audio = original
    assert any(row["last_review"] for row in tables["phrases"])
    assert len(tables["practice_log"]) > 1
    assert len(audio) == 3
    server.be_replaced_by_an_empty_one()

    report = restore(server.old.port, tmp_path)

    assert "Available backups: 2027-01-02, 2027-01-01" in capfd.readouterr().out
    assert "restored from the backup of 2027-01-02" in report
    new = live(server)
    assert server.health()["version"] == new.version
    assert content(new.data) == original
    played = f"http://127.0.0.1:{new.port}/api/recordings/{laptop_library[2]}/audio"
    with urllib.request.urlopen(played) as response:
        assert response.read() == TAKE

    destination = f"yandex:Backup/{new.folder}"
    assert destination in report and remembered(tmp_path) == destination
    assert server.cloud.snapshots(destination)
    assert TAKE in files_below(server.cloud.folder(destination)).values()
    assert files_below(server.cloud.folder()) == source
    assert not source_writes(server)
    for taken in (SOURCE, OLD_REMOTE):
        with pytest.raises(ServiceError, match="already holds backups"):
            back_up(tmp_path, taken)
    assert back_up(tmp_path).endswith(destination)
    assert files_below(server.cloud.folder()) == source


def test_a_server_without_cloud_access_is_restored_and_says_that_no_backup_is_set_up(
    server, library, tmp_path
):
    original = content(library)
    server.be_replaced_by_an_empty_one()
    record(tmp_path, None)
    server.cloud_configured = False

    report = restore(server.old.port, tmp_path, source=SOURCE)

    new = live(server)
    assert content(new.data) == original
    own = f"yandex:Backup/{new.folder}"
    assert "nightly backup could not be set up" in report
    assert f"phrase-gym backup ubuntu@vm --remote {own}" in report
    assert set(system_files(server)) == {UNIT_PATH}
    assert remembered(tmp_path) == SOURCE

    server.cloud_configured = True
    assert back_up(tmp_path).endswith(own)
    assert remembered(tmp_path) == own


def test_a_library_on_the_server_is_replaced_only_after_confirmation(server, library, tmp_path):
    original = content(library)
    old_files, old_system = files_below(server.old.home), system_files(server)
    with pytest.raises(ServiceError) as refusal:
        restore(server.old.port, tmp_path)
    for expected in ("backup of 2027-01-02", "later practice", "uploading", "--replace-library"):
        assert expected in str(refusal.value)
    assert files_below(server.old.home) == old_files
    assert system_files(server) == old_system
    assert [words[0] for words in server.cloud.commands()] == ["lsf"]

    report = restore(server.old.port, tmp_path, replace_library=True)

    new = live(server)
    assert content(new.data) == original
    assert files_below(server.old.home).items() >= old_files.items()
    assert remembered(tmp_path) == f"yandex:Backup/{new.folder}"
    (saved,) = (tmp_path / "laptop-deploy/backups").iterdir()
    assert f"A copy of the replaced database is on this computer: {saved}" in report
    assert "phrase-gym deploy ubuntu@vm --rollback" in report

    deploy(server, tmp_path, rollback=True)
    assert server.health()["bank"] == "old"
    assert system_files(server) == old_system


def test_an_older_date_restores_the_library_of_that_day(server, library, tmp_path):
    server.be_replaced_by_an_empty_one()
    restore(server.old.port, tmp_path, date="2027-01-01")
    tables, _ = content(live(server).data)
    assert len(tables["practice_log"]) == 1
    assert len(content(library)[0]["practice_log"]) > 1


def break_newest_snapshot(server):
    server.cloud.snapshots()[-1].write_bytes(b"damaged")


def lose_take(server):
    (take,) = (path for path in server.cloud.folder().glob("recordings/*/*"))
    take.unlink()


@pytest.mark.parametrize("damage", [break_newest_snapshot, lose_take])
def test_a_damaged_backup_changes_nothing_on_the_server(server, library, tmp_path, damage):
    damage(server)
    before, system = files_below(server.old.home), system_files(server)
    with pytest.raises(ServiceError, match=r"Nothing on the server was changed.*2027-01-01"):
        restore(server.old.port, tmp_path, replace_library=True)
    assert files_below(server.old.home) == before
    assert system_files(server) == system
    assert server.health()["bank"] == "old"


def test_files_waiting_for_deletion_neither_stop_the_restore_nor_lose_used_audio(
    server, library, tmp_path
):
    used = next((library / "references").iterdir())
    original = content(library)
    wait_for_deletion(library, library / "references/gone.wav")
    wait_for_deletion(library, library / "recordings/gone")
    wait_for_deletion(library, used)
    server.cloud.back_up(library, "2027-01-03T0220")
    restore(server.old.port, tmp_path, replace_library=True)
    tables, audio = content(live(server).data)
    assert not tables["cleanup_paths"]
    assert (tables, audio) == original


def test_a_restored_library_that_does_not_start_gives_way_to_the_current_one(
    monkeypatch, server, library, tmp_path
):
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 5)
    server.break_new_releases()
    old_files, old_system = files_below(server.old.root), system_files(server)
    with pytest.raises(ServiceError, match="switch failed.*runs again with its own library"):
        restore(server.old.port, tmp_path, replace_library=True)
    assert server.health()["bank"] == "old"
    assert files_below(server.old.root) == old_files
    assert system_files(server) == old_system
    assert remembered(tmp_path) == OLD_REMOTE


def test_a_first_start_that_fails_leaves_the_server_empty_for_another_try(
    monkeypatch, server, library, tmp_path
):
    server.be_replaced_by_an_empty_one()
    working = (server.programs / "uv").read_text(encoding="utf-8")
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 5)
    server.break_new_releases()
    with pytest.raises(ServiceError, match="without a library again"):
        restore(server.old.port, tmp_path)
    assert not installations(server)
    assert not system_files(server)
    assert remembered(tmp_path) == SOURCE
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 60)
    server.program("uv", working)
    restore(server.old.port, tmp_path)
    assert content(live(server).data) == content(library)


@pytest.mark.parametrize("published", [False, True])
def test_a_started_library_stays_when_its_address_is_not_confirmed(
    server, library, tmp_path, published
):
    server.be_replaced_by_an_empty_one()
    tailscale = server.programs / "tailscale"
    working = tailscale.read_text(encoding="utf-8")
    opened = tmp_path / "opened"
    failing = f"{f'touch {opened}; ' if published else ''}exit 1"
    server.program(
        "tailscale",
        working.replace('case "$1 $2" in\n', f"case \"$1 $2\" in\n'serve --bg') {failing} ;;\n", 1),
    )
    with pytest.raises(ServiceError, match="restored and runs.*--replace-library"):
        restore(server.old.port, tmp_path)
    assert opened.exists() is published
    first = live(server)
    assert "bank" not in server.health()
    assert content(first.data) == content(library)

    server.program("tailscale", working)
    restore(server.old.port, tmp_path, replace_library=True)
    assert live(server) != first
    assert content(first.data) == content(live(server).data) == content(library)


def test_a_backup_that_fails_to_start_is_not_blamed_on_the_cloud(
    monkeypatch, server, library, tmp_path
):
    server.be_replaced_by_an_empty_one()
    monkeypatch.setattr(restored_server, "nightly_script", lambda *args: "exit 1")
    report = restore(server.old.port, tmp_path)
    assert content(live(server).data) == content(library)
    assert "nightly backup could not be set up" in report
    assert "cannot use the cloud" not in report
    own = f"yandex:Backup/{live(server).folder}"
    assert f"phrase-gym backup ubuntu@vm --remote {own}" in report
    assert remembered(tmp_path) == SOURCE


def test_the_new_backup_folder_lies_beside_the_named_source(server, library, tmp_path):
    source = "yandex:Other/library"
    server.cloud.back_up(library, "2027-01-03T0220", source)
    server.be_replaced_by_an_empty_one()
    record(tmp_path, None)
    restore(server.old.port, tmp_path, source=source)
    own = f"yandex:Other/{live(server).folder}"
    assert remembered(tmp_path) == own
    assert server.cloud.snapshots(own)


def damage_database(data):
    (data / DATABASE_NAME).write_bytes(b"not a database" * 100)


def remove_database(data):
    (data / DATABASE_NAME).unlink()


@pytest.mark.parametrize("damage", [damage_database, remove_database])
def test_a_damaged_library_is_replaced_although_it_cannot_be_copied(
    server, library, laptop_library, tmp_path, damage
):
    original = content(library)
    damage(Path(server.old.data))
    old_files = files_below(server.old.root)
    if damage is damage_database:
        with pytest.raises(ServiceError):
            deploy(server, tmp_path, switch_library=laptop_library[0])
        assert installations(server) == [server.old.folder]
    report = restore(server.old.port, tmp_path, replace_library=True)
    assert "No copy of the replaced database could be made" in report
    assert server.old.data in report
    assert content(live(server).data) == original
    assert files_below(server.old.root) == old_files


def test_a_failed_restore_over_a_library_that_did_not_run_says_so(
    monkeypatch, server, library, tmp_path
):
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 2)
    server.stop()
    broken = Path(server.old.release) / "bin/phrase-gym"
    broken.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    old_system = system_files(server)
    server.break_new_releases()
    with pytest.raises(ServiceError, match="It did not answer before the switch either"):
        restore(server.old.port, tmp_path, replace_library=True)
    assert system_files(server) == old_system
    with pytest.raises(ServiceError, match="no previous installation"):
        deploy(server, tmp_path, rollback=True)


def test_without_a_new_backup_the_replaced_library_no_longer_thins_the_source(
    server, library, tmp_path
):
    unit = server.system(SERVICE_PATH)
    unit.write_text(unit.read_text(encoding="utf-8").replace(OLD_REMOTE, SOURCE), encoding="utf-8")
    old_system = system_files(server)
    server.cloud_configured = False
    report = restore(server.old.port, tmp_path, replace_library=True)
    assert "nightly backup could not be set up" in report
    assert not {SERVICE_PATH, TIMER_PATH, SCRIPT_PATH} & set(system_files(server))
    assert remembered(tmp_path) == SOURCE

    deploy(server, tmp_path, rollback=True)
    assert system_files(server) == old_system
    assert remembered(tmp_path) == SOURCE


def test_returning_to_a_library_without_backups_keeps_the_record_of_the_source(
    server, library, tmp_path
):
    for path in (SERVICE_PATH, TIMER_PATH, SCRIPT_PATH):
        server.system(path).unlink()
    server.cloud_configured = False
    restore(server.old.port, tmp_path, replace_library=True)
    deploy(server, tmp_path, rollback=True)
    assert server.health()["bank"] == "old"
    assert remembered(tmp_path) == SOURCE


def test_a_morning_archive_restores_without_the_cloud(server, library, tmp_path):
    original = content(library)
    archive = morning_archive(server, tmp_path)
    server.be_replaced_by_an_empty_one()
    record(tmp_path, None)
    server.cloud_configured = False
    server.cloud.log.write_text("", encoding="utf-8")
    report = restore(server.old.port, tmp_path, source=str(archive))
    assert content(live(server).data) == original
    assert "nightly backup could not be set up" in report
    assert not (tmp_path / "laptop-deploy/backup-destination").exists()
    assert {words[0] for words in server.cloud.commands()} == {"lsd"}


def morning_archive(server, tmp_path):
    """Packs the newest cloud snapshot like the learner's own morning job."""
    folder = server.cloud.folder()
    database = tmp_path / "morning.sqlite3"
    database.write_bytes(zlib.decompress(server.cloud.snapshots()[-1].read_bytes()))
    archive = tmp_path / "phrase-gym-20261227-153503_2027-01-02.tar.gz"
    with tarfile.open(archive, "w:gz") as packed:
        packed.add(database, DATABASE_NAME)
        for name in ("references", "recordings"):
            packed.add(folder / name, name)
    return archive


def package(tmp_path, *steps):
    folder = tmp_path / "wheel/phrase_gym/server/schema"
    folder.mkdir(parents=True)
    for step in steps:
        (folder / f"{step}.sql").write_text("", encoding="utf-8")
    archive = shutil.make_archive(str(tmp_path / "package"), "zip", tmp_path / "wheel")
    return Path(archive).rename(tmp_path / f"phrase_gym-{__version__}-py3-none-any.whl")


def test_the_package_file_decides_which_backups_can_be_restored(server, library, tmp_path):
    before = files_below(server.old.home)
    wheel = package(tmp_path, "0016", "0017")
    with pytest.raises(ServiceError, match=r"made by a newer Phrase Gym.*Nothing on the server"):
        restore(server.old.port, tmp_path, replace_library=True, wheel=wheel)
    assert files_below(server.old.home) == before
    execute(library, "UPDATE meta SET value='21' WHERE key='schema_version'")
    server.cloud.back_up(library, "2027-01-04T0220")
    with pytest.raises(ServiceError, match="made by a newer Phrase Gym"):
        restore(server.old.port, tmp_path, replace_library=True)
    assert files_below(server.old.home) == before


def test_another_address_is_refused_before_the_download(server, library, tmp_path):
    status = {"BackendState": "Running", "Self": {"DNSName": "vm.example.ts.net."}}
    server.program(
        "tailscale",
        f"#!/bin/sh\ncase \"$1\" in\nstatus) echo '{json.dumps(status)}' ;;\n"
        "serve) echo '{}' ;;\nesac\n",
    )
    with pytest.raises(ServiceError, match="keep that address"):
        restore(server.old.port, tmp_path, replace_library=True, https_port=9443)
    assert [words[0] for words in server.cloud.commands()] == ["lsf"]


def test_a_backup_of_an_older_release_is_upgraded_on_the_server(server, tmp_path):
    bank = tmp_path / "bank"
    rows = FIRST_BANK
    for name in ("one", "two"):
        rows = rows.replace(f"/tmp/{name}.wav", f"{bank}/references/{name}.wav")
    library_at(bank, 16, rows)
    (bank / "references").mkdir()
    for name in ("one", "two"):
        (bank / f"references/{name}.wav").write_bytes(name.encode())
    server.cloud.back_up(bank, "2026-12-26T0220")
    server.be_replaced_by_an_empty_one()
    restore(server.old.port, tmp_path, source=SOURCE)
    tables, audio = content(live(server).data)
    assert {"key": "schema_version", "value": str(max(STEPS))} in tables["meta"]
    assert audio == {"references/one.wav": b"one", "references/two.wav": b"two"}
