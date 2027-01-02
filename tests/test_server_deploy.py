import argparse
import base64
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from phrase_gym.deploy import (
    package_choice,
    remote_host,
    server_deploy,
    server_release,
    tailscale_route,
)
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import ServerInstall, server_unit
from phrase_gym.deploy.service import ServiceError
from phrase_gym.server import storage

ORIGIN = "https://vm.example.ts.net:8443"
INSTALL = ServerInstall("ubuntu", "/home/ubuntu", "1.2.3", 8020, ORIGIN)
NEIGHBOUR = {
    "TCP": {"443": {"HTTPS": True}},
    "Web": {"vm.example.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8000"}}}},
}


class FakeHost:
    """Answers the probes and records every other script in order."""

    def __init__(self, serve=NEIGHBOUR, state="Running", database=b"", fail_on=None):
        self.serve, self.state, self.database, self.fail_on = serve, state, database, fail_on
        self.scripts, self.destination = [], "ubuntu@vm"

    def capture(self, script):
        if script == "tailscale status --json":
            return json.dumps(
                {"BackendState": self.state, "Self": {"DNSName": "vm.example.ts.net."}}
            )
        if script == "tailscale serve status --json":
            return json.dumps(self.serve)
        if script.startswith("if [ -f"):
            return ""
        return "ubuntu\n/home/ubuntu\n"

    def run(self, script):
        self.scripts.append(script)
        if self.fail_on and self.fail_on in script:
            raise ServiceError("failed")

    def upload(self, script, write):
        self.scripts.append(script)
        self.sent = io.BytesIO()
        write(self.sent)

    def download(self, script, output):
        self.scripts.append(script)
        if self.fail_on == "download":
            raise ServiceError("failed")
        output.write(self.database)


def deploy(
    monkeypatch,
    tmp_path,
    host,
    reachable=True,
    https_port=8443,
    wheel=None,
    checkout=None,
    ref=None,
    version="1.2.3",
):
    monkeypatch.setattr(server_deploy, "RemoteHost", lambda destination: host)
    monkeypatch.setattr(package_choice, "source_checkout", lambda: checkout)
    monkeypatch.setattr(package_choice, "__version__", version)
    monkeypatch.setattr(server_deploy, "reachable_from_here", lambda install: reachable)
    args = argparse.Namespace(
        host="ubuntu@vm",
        https_port=https_port,
        port=8020,
        library=None,
        wheel=wheel,
        ref=ref,
        switch_library=None,
        rollback=False,
    )
    return server_deploy.deploy_server(args, tmp_path)


def step(host, text):
    return next(index for index, script in enumerate(host.scripts) if text in script)


def test_deploy_installs_this_release_and_publishes_it_only_when_healthy(monkeypatch, tmp_path):
    host = FakeHost(database=b"library")
    report = deploy(monkeypatch, tmp_path, host)
    order = [
        step(host, "phrase-gym==1.2.3"),
        step(host, "sqlite3"),
        step(host, "systemctl restart phrase-gym"),
        step(host, "/api/health"),
        step(host, "tailscale serve --bg --yes --https=8443 http://127.0.0.1:8020"),
        step(host, "rm -rf"),
    ]
    assert order == sorted(order)
    assert f"phrase-gym-coach install --url {ORIGIN}" in report
    assert "git" not in "".join(host.scripts)
    (backup,) = (tmp_path / "backups").iterdir()
    assert backup.read_bytes() == b"library"
    if os.name == "posix":
        assert backup.stat().st_mode & 0o777 == 0o600


def test_a_package_file_replaces_the_published_release(monkeypatch, tmp_path):
    wheel = tmp_path / "phrase_gym-9.1.0.dev2-py3-none-any.whl"
    wheel.write_bytes(b"package")
    host = FakeHost()
    report = deploy(monkeypatch, tmp_path, host, wheel=wheel)
    assert host.sent.getvalue() == b"package"
    installed = host.scripts[step(host, "uv pip install")]
    assert f"/home/ubuntu/phrase-gym/package/{wheel.name}" in installed
    assert "phrase-gym==" not in installed
    assert '"version":"9.1.0.dev2"' in host.scripts[step(host, "/api/health")]
    assert "Phrase Gym 9.1.0.dev2 runs at" in report


def test_ref_deploys_exactly_that_version_of_the_checkout(monkeypatch, tmp_path):
    def build(checkout, ref, folder):
        assert (checkout, ref) == (tmp_path / "checkout", "abc1234")
        wheel = folder / "phrase_gym-1.0.1+gabc1234-py3-none-any.whl"
        wheel.write_bytes(b"this commit")
        return wheel

    monkeypatch.setattr(package_choice, "build_ref", build)
    host = FakeHost()
    report = deploy(monkeypatch, tmp_path, host, checkout=tmp_path / "checkout", ref="abc1234")
    assert host.sent.getvalue() == b"this commit"
    assert "phrase-gym==" not in host.scripts[step(host, "uv pip install")]
    assert '"version":"1.0.1+gabc1234"' in host.scripts[step(host, "/api/health")]
    assert "Phrase Gym 1.0.1+gabc1234 runs at" in report


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"checkout": "/src/phrase-gym"}, "installed from source in /src/phrase-gym.*--ref"),
        ({"version": "1.0.2+gabc1234"}, "not on PyPI"),
        ({"ref": "v1.0.2"}, "needs Phrase Gym installed with -e"),
    ],
)
def test_an_unclear_source_is_refused_before_the_server_is_contacted(
    monkeypatch, tmp_path, options, message
):
    host = FakeHost()
    with pytest.raises(ServiceError, match=message):
        deploy(monkeypatch, tmp_path, host, **options)
    assert host.scripts == []


@pytest.mark.parametrize("name", ["other-1.0-py3-none-any.whl", "phrase_gym-1.0.tar.gz"])
def test_another_file_is_refused_before_the_server_is_contacted(monkeypatch, tmp_path, name):
    (tmp_path / name).write_bytes(b"")
    host = FakeHost()
    with pytest.raises(ServiceError, match="not a phrase-gym package file"):
        deploy(monkeypatch, tmp_path, host, wheel=tmp_path / name)
    assert host.scripts == []


def test_the_first_deploy_leaves_no_empty_backup(monkeypatch, tmp_path):
    deploy(monkeypatch, tmp_path, FakeHost())
    assert list((tmp_path / "backups").iterdir()) == []


def test_a_failed_backup_stops_before_the_running_server_is_touched(monkeypatch, tmp_path):
    host = FakeHost(fail_on="download")
    with pytest.raises(ServiceError):
        deploy(monkeypatch, tmp_path, host)
    assert not any("systemctl" in script for script in host.scripts)
    assert list((tmp_path / "backups").iterdir()) == []


def test_an_unhealthy_release_is_not_published_and_keeps_the_old_one(monkeypatch, tmp_path):
    host = FakeHost(fail_on="/api/health")
    with pytest.raises(ServiceError):
        deploy(monkeypatch, tmp_path, host)
    assert not any("tailscale serve" in s or "rm -rf" in s for s in host.scripts)


def test_a_port_used_by_another_app_is_refused_before_any_change(monkeypatch, tmp_path):
    host = FakeHost()
    with pytest.raises(ServiceError, match="Another app already uses vm.example.ts.net:443"):
        deploy(monkeypatch, tmp_path, host, https_port=443)
    assert host.scripts == []


def test_a_disconnected_server_is_refused_before_any_change(monkeypatch, tmp_path):
    host = FakeHost(state="NeedsLogin")
    with pytest.raises(ServiceError, match="Tailscale is not connected"):
        deploy(monkeypatch, tmp_path, host)
    assert host.scripts == []


def test_an_address_closed_to_this_computer_is_reported(monkeypatch, tmp_path):
    report = deploy(monkeypatch, tmp_path, FakeHost(), reachable=False)
    assert "This computer cannot open that address" in report


def test_the_route_of_an_earlier_deploy_is_reused_but_never_a_public_one():
    address = "vm.example.ts.net:8443"
    config = {
        "TCP": {"8443": {"HTTPS": True}},
        "Web": {address: {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8020"}}}},
    }
    tailscale_route.require_free_route(config, ORIGIN, 8443, 8020)
    with pytest.raises(ServiceError, match="Funnel"):
        tailscale_route.require_free_route(
            {**config, "AllowFunnel": {address: True}}, ORIGIN, 8443, 8020
        )
    with pytest.raises(ServiceError, match="Another app"):
        tailscale_route.require_free_route({"TCP": {"8443": {}}}, ORIGIN, 8443, 8020)


def test_the_unit_waits_for_tailscale_and_sees_only_its_own_folder():
    unit = server_unit(INSTALL)
    assert "tailscale ip -4" in unit
    assert (
        "ExecStart=/home/ubuntu/phrase-gym/releases/1.2.3/bin/phrase-gym run --port 8020 "
        f"--data-dir /home/ubuntu/phrase-gym/data --tailscale-origin {ORIGIN}\n"
    ) in unit
    for line in (
        "User=ubuntu",
        "ProtectSystem=strict",
        "ProtectHome=tmpfs",
        "BindReadOnlyPaths=/home/ubuntu/phrase-gym",
        "BindPaths=/home/ubuntu/phrase-gym/data",
        "MemoryMax=300M",
    ):
        assert f"{line}\n" in unit


@pytest.mark.skipif(sys.platform == "win32", reason="the script runs in the server's bash")
def test_the_health_check_ends_when_another_app_holds_the_port_silently(monkeypatch, tmp_path):
    monkeypatch.setattr(server_release, "HEALTH_SECONDS", 1)
    sudo = tmp_path / "sudo"
    sudo.write_text("#!/bin/sh\necho journal\n", encoding="utf-8")
    sudo.chmod(0o755)
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        install = ServerInstall("ubuntu", "/home/ubuntu", "1.2.3", silent.getsockname()[1], ORIGIN)
        result = subprocess.run(
            ["bash", "-c", server_release.health_script(install)],
            env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
            capture_output=True,
            text=True,
            timeout=30,
        )
    assert result.returncode == 1
    assert "did not start within 1 s" in result.stderr
    assert "journal" in result.stderr


def test_deploy_backs_up_the_database_the_server_uses():
    assert server_release.DATABASE_NAME == storage.DATABASE_NAME


@pytest.mark.skipif(sys.platform == "win32", reason="the script runs in the server's bash")
def test_the_snapshot_includes_changes_still_in_the_journal(tmp_path):
    install = ServerInstall("ubuntu", str(tmp_path), "1.2.3", 8020, ORIGIN)
    (tmp_path / "phrase-gym/data").mkdir(parents=True)
    (tmp_path / "phrase-gym/releases/1.2.3/bin").mkdir(parents=True)
    (tmp_path / "phrase-gym/releases/1.2.3/bin/python").symlink_to(sys.executable)
    snapshot = tmp_path / "snapshot.sqlite3"
    live = tmp_path / "phrase-gym/data" / server_release.DATABASE_NAME
    with closing(sqlite3.connect(live)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE notes (text TEXT)")
        connection.execute("INSERT INTO notes VALUES ('kept')")
        connection.commit()
        result = subprocess.run(
            ["bash", "-c", server_release.snapshot_script(install, install.data)],
            capture_output=True,
            check=True,
        )
    snapshot.write_bytes(result.stdout)
    with closing(sqlite3.connect(snapshot)) as connection:
        assert connection.execute("SELECT text FROM notes").fetchall() == [("kept",)]


def test_scripts_reach_the_server_intact_and_failures_name_the_host(monkeypatch):
    calls = []

    def run(command, **options):
        calls.append(command)
        return subprocess.CompletedProcess(command, 3, b"")

    monkeypatch.setattr(remote_host.subprocess, "run", run)
    script = "echo \"$HOME\" 'quoted' 100%"
    with pytest.raises(ServiceError, match="ubuntu@vm: exit code 3"):
        RemoteHost("ubuntu@vm").run(script)
    program, destination, command = calls[0]
    assert (program, destination) == ("ssh", "ubuntu@vm")
    sent = base64.b64decode(command.split()[1]).decode()
    assert sent == f"set -euo pipefail\n{script}"
