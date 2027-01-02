"""A server played by this computer: real scripts, release and service, but fake system programs."""

import json
import os
import shutil
import signal
import sqlite3
import sys
import time
import urllib.request
from contextlib import closing
from pathlib import Path

from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import SCRIPT_PATH, SERVICE_PATH, TIMER_PATH
from phrase_gym.deploy.server_unit import DATABASE_NAME, UNIT_PATH, ServerInstall, parse_unit
from phrase_gym.deploy.service import ServiceError
from tests.cloud_disk import CloudDisk
from tests.executables import process_running, python_program

TAKE = b"complete saved take"
SYSTEM_PATHS = (UNIT_PATH, SERVICE_PATH, TIMER_PATH, SCRIPT_PATH)
OLD_REMOTE = "yandex:Backup/phrase-gym"
# Written by release 0.9.1, so a changed template and its parser cannot pass by agreeing.
RELEASED_UNITS = Path(__file__).parent / "released_units"

SYSTEMCTL = """
import os, signal, subprocess, sys, time
from pathlib import Path
state = Path({state!r})
words = [word for word in sys.argv[1:] if not word.startswith("--")]
def command(unit):
    text = (state / "etc/systemd/system" / unit).read_text(encoding="utf-8")
    line = next(line for line in text.splitlines() if line.startswith("ExecStart="))
    return line.removeprefix("ExecStart=").replace("/usr/local/bin", str(state / "usr/local/bin"))
with (state / "systemctl.log").open("a", encoding="utf-8") as log:
    log.write(" ".join(words) + "\\n")
failing = state / "failing"
def stop():
    running = state / "pid"
    if running.exists():
        pid = int(running.read_text(encoding="utf-8"))
        try:
            os.kill(pid, signal.SIGTERM)
            while True:
                time.sleep(0.05)
                os.kill(pid, 0)
        except ProcessLookupError:
            pass
if words == ["disable", "phrase-gym"]:
    stop()
if words == ["restart", "phrase-gym"]:
    if failing.exists() and failing.read_text(encoding="utf-8") in command("phrase-gym.service"):
        failing.unlink()
        sys.exit("restart refused")
    stop()
    with (state / "service.log").open("ab") as log:
        process = subprocess.Popen(
            command("phrase-gym.service").split(), stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    (state / "pid").write_text(str(process.pid), encoding="utf-8")
    (state / "running").write_text(command("phrase-gym.service"), encoding="utf-8")
if words == ["start", "phrase-gym-backup.service"]:
    subprocess.run(command("phrase-gym-backup.service").split(), check=True)
"""

UV = """#!/bin/bash
[ "$1" = venv ] || exit 0
for release; do :; done
mkdir -p "$release/bin"
printf '#!/bin/sh\\nexec "{python}" "$@"\\n' > "$release/bin/python"
printf '#!/bin/sh\\n{start}\\n' > "$release/bin/phrase-gym"
chmod 755 "$release/bin/python" "$release/bin/phrase-gym"
"""

OLD_SERVER = """
import http.server, sys
class Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{{"status":"ok","version":"{version}","bank":"old"}}')
    def log_message(self, *args):
        pass
http.server.HTTPServer(("127.0.0.1", int(sys.argv[3])), Health).serve_forever()
"""


class LocalHost(RemoteHost):
    """Runs the server's scripts in this computer's bash, through the real transport."""

    def __init__(self, monkeypatch, tmp_path):
        super().__init__("ubuntu@vm")
        self.programs = tmp_path / "programs"
        self.programs.mkdir()
        self.program("ssh", '#!/bin/sh\nshift\nexec bash -c "$1"\n')
        monkeypatch.setenv("PATH", f"{self.programs}:{os.environ['PATH']}")

    def program(self, name, source):
        path = self.programs / name
        path.write_text(source, encoding="utf-8")
        path.chmod(0o755)


class LocalServer(LocalHost):
    """Has an older installation with a library that this release cannot open."""

    def __init__(self, monkeypatch, tmp_path, port, version):
        super().__init__(monkeypatch, tmp_path)
        self.state = tmp_path / "server"
        self.connected, self.connection_ends_at = True, None
        self.cloud, self.cloud_configured = CloudDisk(tmp_path, self.programs), True
        self.disk = self.cloud.root
        self.old = ServerInstall(
            "ubuntu", str(tmp_path / "vm"), version, port, "https://vm.example.ts.net:8443"
        )
        monkeypatch.setenv("HOME", self.old.home)
        self.program("sudo", '#!/bin/sh\nexec "$@"\n')
        self.program("id", "#!/bin/sh\necho ubuntu\n")
        self.program("journalctl", f"#!/bin/sh\ntail -n 30 {self.state}/service.log\n")
        self.program("uv", UV.format(python=sys.executable, start=self.start_command()))
        python_program(self.programs / "systemctl", SYSTEMCTL.format(state=str(self.state)))
        address = "vm.example.ts.net:8443"
        proxy = {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{port}"}}}
        answers = {
            "status": {"BackendState": "Running", "Self": {"DNSName": "vm.example.ts.net."}},
            "serve": {"TCP": {"8443": {"HTTPS": True}}, "Web": {address: proxy}},
        }
        self.program(
            "tailscale",
            '#!/bin/sh\ncase "$1 $2" in\n'
            f"'status --json') echo '{json.dumps(answers['status'])}' ;;\n"
            f"'serve status') echo '{json.dumps(answers['serve'])}' ;;\nesac\n",
        )
        self.install_old_bank()

    def start_command(self):
        return f'exec "{sys.executable}" -m phrase_gym.server.main "$@"'

    def break_new_releases(self):
        self.program("uv", UV.format(python=sys.executable, start="echo broken release; exit 1"))

    def install_old_bank(self):
        data, release = Path(self.old.data), Path(self.old.release)
        (data / "references").mkdir(parents=True)
        (data / "references/old.wav").write_bytes(b"old reference")
        with closing(sqlite3.connect(data / DATABASE_NAME)) as connection:
            connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO meta VALUES ('schema_version', '15')")
            connection.execute("CREATE TABLE phrases (id TEXT, reference_path TEXT)")
            connection.commit()
        python_program(release / "bin/phrase-gym", OLD_SERVER.format(version=self.old.version))
        self.program("python-of-old-release", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
        shutil.copy(self.programs / "python-of-old-release", release / "bin/python")
        for path, content in (
            *((path, self.released_unit(path)) for path in (UNIT_PATH, SERVICE_PATH, TIMER_PATH)),
            (SCRIPT_PATH, "old backup job"),
        ):
            self.system(path).parent.mkdir(parents=True, exist_ok=True)
            self.system(path).write_text(content, encoding="utf-8")
        snapshots = self.disk / "Backup/phrase-gym"
        snapshots.mkdir(parents=True)
        for day in range(10, 30):
            (snapshots / f"phrase-gym-2026-11-{day}T0220Z.sqlite3.zst").write_bytes(b"old")
        self.run("systemctl restart phrase-gym")

    def released_unit(self, path):
        unit = (RELEASED_UNITS / Path(path).name).read_text(encoding="utf-8")
        return (
            unit.replace("/home/ubuntu", self.old.home)
            .replace("releases/0.9.1/", f"releases/{self.old.version}/")
            .replace("--port 8020", f"--port {self.old.port}")
        )

    def fail_next_restart_of(self, folder):
        (self.state / "failing").write_text(f"/{folder}/releases/", encoding="utf-8")

    def be_replaced_by_an_empty_one(self):
        self.stop()
        shutil.rmtree(self.old.home)
        Path(self.old.home).mkdir()
        for path in SYSTEM_PATHS:
            self.system(path).unlink()

    def running(self):
        """The folder of the installation that really runs, whatever the service file says."""
        command = (self.state / "running").read_text(encoding="utf-8")
        return command.split("/releases/")[0].rpartition("/")[2]

    def system(self, path):
        return self.state / path.removeprefix("/")

    def on_this_computer(self, script):
        for folder in ("/etc/systemd/system", "/usr/local/bin"):
            script = script.replace(folder, f"{self.state}{folder}")
        # The computer and the server share the fake rclone, but not its configuration.
        return script if self.cloud_configured else f"export RCLONE_IS_NOT_CONFIGURED=1\n{script}"

    def lose_connection_at(self, text, *, delivered=False):
        self.connection_ends_at, self.delivered = text, delivered

    def reconnect(self):
        self.connected, self.connection_ends_at = True, None

    def _run(self, script, stdout):
        if self.connected and self.connection_ends_at and self.connection_ends_at in script:
            self.connected = False
            if self.delivered:
                super()._run(self.on_this_computer(script), stdout)
        if not self.connected:
            raise ServiceError("ubuntu@vm: connection lost")
        return super()._run(self.on_this_computer(script), stdout)

    def health(self, install=None):
        for _ in range(100):
            try:
                url = f"http://127.0.0.1:{self.old.port}/api/health"
                with urllib.request.urlopen(url, timeout=5) as response:
                    return json.load(response)
            except OSError:
                time.sleep(0.05)
        raise AssertionError((self.state / "service.log").read_text(encoding="utf-8"))

    def restarts(self):
        log = (self.state / "systemctl.log").read_text(encoding="utf-8")
        return log.count("restart phrase-gym\n")

    def stop(self):
        running = self.state / "pid"
        if running.exists() and process_running(pid := int(running.read_text(encoding="utf-8"))):
            os.kill(pid, signal.SIGKILL)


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
