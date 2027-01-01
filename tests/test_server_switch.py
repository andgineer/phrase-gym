import argparse
import json
import shutil
import socket
import sqlite3
import sys
import urllib.request
from contextlib import closing
from pathlib import Path

import pytest

from phrase_gym.deploy import server_backup, server_deploy, server_release, server_switch
from phrase_gym.deploy.server_backup import SCRIPT_PATH, SERVICE_PATH, TIMER_PATH
from phrase_gym.deploy.server_unit import DATABASE_NAME, UNIT_PATH, parse_unit, server_unit
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import __version__
from tests.local_server import OLD_REMOTE, TAKE, LocalServer

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the scripts run in the server's bash"
)
SYSTEM_PATHS = (UNIT_PATH, SERVICE_PATH, TIMER_PATH, SCRIPT_PATH)


@pytest.fixture
def server(monkeypatch, tmp_path):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    # The same version on both sides, because a package file ahead of a release keeps its number.
    found = LocalServer(monkeypatch, tmp_path, port, __version__)
    for module in (server_deploy, server_backup):
        monkeypatch.setattr(module, "RemoteHost", lambda destination: found)
    monkeypatch.setattr(server_deploy, "require_published", lambda: None)
    for module in (server_deploy, server_switch):
        monkeypatch.setattr(module, "reachable_from_here", lambda install: True)
    found.health()
    yield found
    found.stop()


def deploy(server, tmp_path, **options):
    defaults = {
        "library": None,
        "switch_library": None,
        "rollback": False,
        "uploads_finished": True,
        "wheel": None,
        "ref": None,
        "https_port": 8443,
        "port": server.old.port,
    }
    args = argparse.Namespace(host="ubuntu@vm", **{**defaults, **options})
    return server_deploy.deploy_server(args, tmp_path / "laptop-deploy")


def back_up(tmp_path, remote=None):
    args = argparse.Namespace(host="ubuntu@vm", remote=remote)
    return server_backup.install_backup(args, tmp_path / "laptop-deploy")


def files_below(folder):
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in Path(folder).rglob("*")
        if path.is_file()
    }


def system_files(server):
    return {
        path: server.system(path).read_bytes()
        for path in SYSTEM_PATHS
        if server.system(path).exists()
    }


def live(server):
    return parse_unit(server.system(UNIT_PATH).read_text(encoding="utf-8"))


def installations(server):
    return sorted(path.name for path in Path(server.old.home).glob("phrase-gym*"))


def remembered(tmp_path):
    return (tmp_path / "laptop-deploy/backup-destination").read_text(encoding="utf-8").strip()


def test_a_rebuilt_library_goes_live_beside_the_old_one_and_can_be_rolled_back(
    server, tmp_path, laptop_library
):
    folder, _, recording = laptop_library
    old_files, old_system = files_below(server.old.root), system_files(server)
    old_snapshots = files_below(server.disk / "Backup/phrase-gym")

    report = deploy(server, tmp_path, switch_library=folder)

    new = live(server)
    assert new.folder != server.old.folder
    assert "bank" not in server.health()
    audio = f"http://127.0.0.1:{new.port}/api/recordings/{recording}/audio"
    with urllib.request.urlopen(audio) as response:
        assert response.read() == TAKE
    assert files_below(server.old.root) == old_files
    (saved,) = (tmp_path / "laptop-deploy/backups").iterdir()
    with closing(sqlite3.connect(saved)) as connection:
        assert connection.execute("SELECT value FROM meta").fetchall() == [("15",)]

    destination = f"yandex:Backup/{new.folder}"
    assert remembered(tmp_path) == destination
    assert destination in report and OLD_REMOTE in report
    assert "--rollback" in report
    back_up(tmp_path)
    assert remembered(tmp_path) == destination
    snapshots = files_below(server.disk / "Backup" / new.folder)
    assert any(name.endswith(".sqlite3.zst") for name in snapshots)
    assert TAKE in snapshots.values()
    assert files_below(server.disk / "Backup/phrase-gym") == old_snapshots

    deploy(server, tmp_path)
    assert live(server) == new
    assert installations(server) == sorted([server.old.folder, new.folder])
    assert files_below(server.old.root) == old_files
    with pytest.raises(ServiceError, match="belongs to the library in"):
        back_up(tmp_path, f"{OLD_REMOTE}/")

    practised = files_below(new.data)
    report = deploy(server, tmp_path, rollback=True)
    assert server.health()["bank"] == "old"
    assert system_files(server) == old_system
    assert files_below(server.old.root) == old_files
    assert remembered(tmp_path) == OLD_REMOTE
    assert practised[DATABASE_NAME] == files_below(new.data)[DATABASE_NAME]
    assert new.data in report
    with pytest.raises(ServiceError, match="no previous installation"):
        deploy(server, tmp_path, rollback=True)


def test_an_ordinary_deploy_leaves_a_library_it_cannot_open_alone(server, tmp_path):
    before = files_below(server.old.home)
    restarts = server.restarts()
    for wheel in (None, wheel_with_schemas(tmp_path, "0016", "0017")):
        with pytest.raises(ServiceError, match=r"schema 15.*--switch-library"):
            deploy(server, tmp_path, wheel=wheel)
    with pytest.raises(ServiceError, match="schema 15"):
        back_up(tmp_path)
    assert files_below(server.old.home) == before
    assert server.restarts() == restarts


def wheel_with_schemas(tmp_path, *steps):
    folder = tmp_path / "wheel/phrase_gym/server/schema"
    folder.mkdir(parents=True)
    for step in steps:
        (folder / f"{step}.sql").write_text("", encoding="utf-8")
    archive = shutil.make_archive(str(tmp_path / "package"), "zip", tmp_path / "wheel")
    return Path(archive).rename(tmp_path / "phrase_gym-9.0.0-py3-none-any.whl")


def cut_take(folder, recording):
    (take,) = (folder / "recordings").rglob(recording)
    take.write_bytes(b"cut")


def make_unknown_schema(folder, recording):
    with closing(sqlite3.connect(folder / DATABASE_NAME)) as connection:
        connection.execute("UPDATE meta SET value='999'")
        connection.commit()


@pytest.mark.parametrize("damage", [cut_take, make_unknown_schema])
def test_a_copy_that_fails_its_check_never_reaches_the_service(
    server, tmp_path, laptop_library, damage, capfd
):
    folder, _, recording = laptop_library
    damage(folder, recording)
    old_files, old_system, restarts = (
        files_below(server.old.root),
        system_files(server),
        server.restarts(),
    )
    with pytest.raises(ServiceError):
        deploy(server, tmp_path, switch_library=folder)
    reason = capfd.readouterr().err
    assert "did not arrive intact" in reason or "cannot open the copied library" in reason
    assert server.restarts() == restarts
    assert server.health()["bank"] == "old"
    assert system_files(server) == old_system
    assert files_below(server.old.root) == old_files
    assert installations(server) == [server.old.folder]


def test_audio_changed_on_the_way_is_rejected(server, tmp_path, laptop_library, capfd):
    folder = laptop_library[0]
    real = server.program
    real(
        "tar",
        '#!/bin/bash\n/usr/bin/env -S PATH=/usr/bin:/bin tar "$@"\n'
        'find "${@: -1}/references" -type f | head -1 | while read -r f; do echo x >> "$f"; done\n',
    )
    with pytest.raises(ServiceError):
        deploy(server, tmp_path, switch_library=folder)
    assert "did not arrive intact" in capfd.readouterr().err
    assert server.health()["bank"] == "old"


def test_a_release_that_does_not_start_gives_way_to_the_previous_installation(
    monkeypatch, server, tmp_path, laptop_library
):
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 5)
    server.break_new_releases()
    old_files, old_system = files_below(server.old.root), system_files(server)
    with pytest.raises(ServiceError, match="switch failed.*runs again with its own library"):
        deploy(server, tmp_path, switch_library=laptop_library[0])
    assert server.health()["bank"] == "old"
    assert system_files(server) == old_system
    assert files_below(server.old.root) == old_files
    assert remembered(tmp_path) == OLD_REMOTE


def test_a_private_address_that_stops_answering_brings_the_old_installation_back(
    monkeypatch, server, tmp_path, laptop_library
):
    monkeypatch.setattr(
        server_switch, "reachable_from_here", lambda install: install.folder == "phrase-gym"
    )
    with pytest.raises(ServiceError, match="stopped answering"):
        deploy(server, tmp_path, switch_library=laptop_library[0])
    assert server.health()["bank"] == "old"


def test_rolling_back_removes_a_nightly_backup_the_old_installation_never_had(
    server, tmp_path, laptop_library
):
    for path in (SERVICE_PATH, TIMER_PATH, SCRIPT_PATH):
        server.system(path).unlink()
    assert "No nightly backup" in deploy(server, tmp_path, switch_library=laptop_library[0])
    assert back_up(tmp_path).endswith(f"yandex:Backup/{live(server).folder}")
    deploy(server, tmp_path, rollback=True)
    assert set(system_files(server)) == {UNIT_PATH}
    assert not (tmp_path / "laptop-deploy/backup-destination").exists()


def test_a_rollback_whose_restart_fails_can_be_repeated_but_a_finished_one_cannot(
    server, tmp_path, laptop_library
):
    old_system = system_files(server)
    deploy(server, tmp_path, switch_library=laptop_library[0])
    new = live(server)
    server.fail_next_restart_of(server.old.folder)
    with pytest.raises(ServiceError):
        deploy(server, tmp_path, rollback=True)
    assert (live(server), server.running()) == (server.old, new.folder)

    assert new.data in deploy(server, tmp_path, rollback=True)
    assert server.health()["bank"] == "old"
    assert system_files(server) == old_system
    assert remembered(tmp_path) == OLD_REMOTE
    restarts = server.restarts()
    with pytest.raises(ServiceError, match="no previous installation"):
        deploy(server, tmp_path, rollback=True)
    assert server.restarts() == restarts


def test_a_failed_automatic_return_can_be_finished_by_hand(
    monkeypatch, server, tmp_path, laptop_library
):
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 5)
    server.break_new_releases()
    server.fail_next_restart_of(server.old.folder)
    with pytest.raises(ServiceError, match="did not come back.*--rollback"):
        deploy(server, tmp_path, switch_library=laptop_library[0])
    deploy(server, tmp_path, rollback=True)
    assert server.health()["bank"] == "old"
    assert server.running() == server.old.folder
    assert remembered(tmp_path) == OLD_REMOTE


def test_repeating_a_rollback_never_skips_to_an_even_older_installation(
    server, tmp_path, laptop_library
):
    deploy(server, tmp_path, switch_library=laptop_library[0])
    second = live(server)
    deploy(server, tmp_path, switch_library=laptop_library[0])
    assert live(server).folder != second.folder
    server.fail_next_restart_of(second.folder)
    with pytest.raises(ServiceError):
        deploy(server, tmp_path, rollback=True)
    deploy(server, tmp_path, rollback=True)
    assert (live(server), server.running()) == (second, second.folder)
    assert remembered(tmp_path) == f"yandex:Backup/{second.folder}"
    deploy(server, tmp_path, rollback=True)
    assert (live(server), server.running()) == (server.old, server.old.folder)


def test_a_rollback_after_a_switch_that_never_started_stays_on_the_running_installation(
    server, tmp_path, laptop_library
):
    deploy(server, tmp_path, switch_library=laptop_library[0])
    second = live(server)
    server.lose_connection_at("systemctl restart phrase-gym")
    with pytest.raises(ServiceError, match="did not come back.*--rollback"):
        deploy(server, tmp_path, switch_library=laptop_library[0])
    server.reconnect()
    assert (live(server), server.running()) == (second, second.folder)
    deploy(server, tmp_path, rollback=True)
    assert (live(server), server.running()) == (second, second.folder)
    assert remembered(tmp_path) == f"yandex:Backup/{second.folder}"


@pytest.mark.parametrize("delivered", [True, False])
def test_a_finished_rollback_is_reported_even_when_the_connection_ends_with_it(
    server, tmp_path, laptop_library, delivered
):
    deploy(server, tmp_path, switch_library=laptop_library[0])
    second = live(server)
    deploy(server, tmp_path, switch_library=laptop_library[0])
    marker = Path(live(server).root) / "previous/unfinished-rollback"
    server.lose_connection_at(f"rm -f {marker}", delivered=delivered)
    assert second.data in deploy(server, tmp_path, rollback=True)
    assert not server.connected
    assert marker.exists() is not delivered
    server.reconnect()
    assert (live(server), server.running()) == (second, second.folder)
    if not delivered:
        deploy(server, tmp_path, rollback=True)
        assert (live(server), server.running()) == (second, second.folder)


def test_a_library_left_without_its_nightly_backup_is_reported(server, tmp_path, laptop_library):
    left_behind = server.system(SERVICE_PATH).read_bytes()
    deploy(server, tmp_path, switch_library=laptop_library[0])
    assert "nightly backup covers" not in deploy(server, tmp_path)
    server.system(SERVICE_PATH).write_bytes(left_behind)
    report = deploy(server, tmp_path)
    assert f"nightly backup covers {server.old.data}" in report
    assert "run phrase-gym backup ubuntu@vm" in report
    assert back_up(tmp_path).endswith(f"yandex:Backup/{live(server).folder}")


def test_after_a_rollback_the_backup_folder_of_the_newer_library_is_refused(
    server, tmp_path, laptop_library
):
    deploy(server, tmp_path, switch_library=laptop_library[0])
    newer = live(server).folder
    deploy(server, tmp_path, rollback=True)
    before = system_files(server)
    with pytest.raises(ServiceError, match=f"belongs to the library in .*{newer}"):
        back_up(tmp_path, f"yandex:Backup/{newer}/")
    assert system_files(server) == before


def test_unfinished_uploads_and_another_address_are_refused_before_any_change(
    server, tmp_path, laptop_library
):
    before = files_below(server.old.home)
    with pytest.raises(ServiceError, match="--uploads-finished"):
        deploy(server, tmp_path, switch_library=laptop_library[0], uploads_finished=False)
    server.program("tailscale", other_route(server))
    with pytest.raises(ServiceError, match="keep that address"):
        deploy(server, tmp_path, switch_library=laptop_library[0], https_port=9443)
    assert files_below(server.old.home) == before


def other_route(server):
    status = {"BackendState": "Running", "Self": {"DNSName": "vm.example.ts.net."}}
    return (
        '#!/bin/sh\ncase "$1" in\n'
        f"status) echo '{json.dumps(status)}' ;;\nserve) echo '{{}}' ;;\nesac\n"
    )


def test_an_unfamiliar_service_file_stops_the_deployment(server, tmp_path):
    changed = server_unit(server.old).replace(server.old.data, "/srv/elsewhere")
    server.system(UNIT_PATH).write_text(changed, encoding="utf-8")
    with pytest.raises(ServiceError, match="library in use is unknown"):
        deploy(server, tmp_path)
