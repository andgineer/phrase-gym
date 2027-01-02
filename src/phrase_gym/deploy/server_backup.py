import argparse
import base64
import re
import shlex
from importlib.resources import files
from pathlib import Path

from phrase_gym.deploy.backup_job import SNAPSHOT_NAME
from phrase_gym.deploy.backup_record import (
    deploy_folder,
    recorded_destination,
    remember_destination,
)
from phrase_gym.deploy.live_server import live_install, require_openable, server_file
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME, DEFAULT_FOLDER, ServerInstall
from phrase_gym.deploy.service import ServiceError

DEFAULT_REMOTE = "yandex:Backup/phrase-gym"
SCRIPT_PATH = "/usr/local/bin/phrase-gym-backup"
UNIT = "phrase-gym-backup"
SERVICE_PATH = f"/etc/systemd/system/{UNIT}.service"
TIMER_UNIT = f"{UNIT}.timer"
TIMER_PATH = f"/etc/systemd/system/{TIMER_UNIT}"
BACKUP_FILES = ((SCRIPT_PATH, "755"), (SERVICE_PATH, "644"), (TIMER_PATH, "644"))
START_LINE = re.compile(rf"^ExecStart={SCRIPT_PATH} (?P<data>\S+) (?P<remote>.+)$", re.MULTILINE)


def add_backup_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("host", help="SSH destination, for example ubuntu@203.0.113.10")
    parser.add_argument(
        "--remote",
        help="rclone folder for the database snapshots and audio (default: the one in use, "
        f"at first {DEFAULT_REMOTE})",
    )


def service_unit(install: ServerInstall, remote: str) -> str:
    return f"""\
[Unit]
Description=Back up the Phrase Gym library
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User={install.user}
ExecStart={SCRIPT_PATH} {install.data} {remote}
Nice=19
IOSchedulingClass=idle
MemoryHigh=150M
MemoryMax=200M
TimeoutStartSec=3h
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths={install.data}
PrivateTmp=true
"""


TIMER = """\
[Unit]
Description=Back up the Phrase Gym library every night

[Timer]
OnCalendar=*-*-* 02:20:00 UTC
RandomizedDelaySec=10min
Persistent=true

[Install]
WantedBy=timers.target
"""


def destination_script(remote: str) -> str:
    # rclone cannot list a folder that does not exist yet, which the first backup would do.
    return f"""\
for tool in rclone zstd python3; do
  command -v $tool >/dev/null || {{ echo "Install $tool on the server first." >&2; exit 1; }}
done
rclone lsd {shlex.quote(remote.partition(":")[0] + ":")} >/dev/null || {{
  echo "rclone on the server cannot open {shlex.quote(remote)}; configure it first." >&2; exit 1; }}
rclone mkdir {shlex.quote(remote)}
"""


def check_script(install: ServerInstall, remote: str) -> str:
    database = shlex.quote(f"{install.data}/{DATABASE_NAME}")
    return f"""\
test -s {database} || {{
  echo "There is no Phrase Gym library on the server yet; deploy it first." >&2; exit 1; }}
{destination_script(remote)}"""


def write_root_file(path: str, content: str, mode: str) -> str:
    encoded = base64.b64encode(content.encode()).decode()
    return f"echo {encoded} | base64 -d | sudo tee {path} >/dev/null\nsudo chmod {mode} {path}\n"


def setup_script(install: ServerInstall, remote: str) -> str:
    job = files("phrase_gym.deploy").joinpath("backup_job.py").read_text(encoding="utf-8")
    contents = (job, service_unit(install, remote), TIMER)
    written = [
        write_root_file(path, content, mode)
        for (path, mode), content in zip(BACKUP_FILES, contents, strict=True)
    ]
    return (
        "".join(written)
        + f"sudo systemctl daemon-reload\nsudo systemctl enable --quiet --now {TIMER_UNIT}\n"
    )


def nightly_script(install: ServerInstall, remote: str) -> str:
    """Leaves the first upload running, because it can take longer than the switch may wait."""
    return setup_script(install, remote) + f"sudo systemctl start --no-block {UNIT}.service\n"


def remove_nightly_script() -> str:
    """An installation left behind must not go on thinning the backups it wrote."""
    paths = " ".join(path for path, _ in BACKUP_FILES)
    return (
        f"sudo systemctl disable --quiet --now {TIMER_UNIT} 2>/dev/null || true\n"
        f"sudo rm -f {paths}\nsudo systemctl daemon-reload\n"
    )


def nightly_destination(host: RemoteHost, install: ServerInstall) -> str | None:
    line = START_LINE.search(server_file(host, SERVICE_PATH))
    return line["remote"] if line and line["data"] == install.data else None


def uncovered_note(host: RemoteHost, install: ServerInstall) -> list[str]:
    """A switch that died on the way leaves the nightly job on the previous library."""
    line = START_LINE.search(server_file(host, SERVICE_PATH))
    if not line or line["data"] == install.data:
        return []
    return [
        f"The nightly backup covers {line['data']}, not this library; "
        f"run phrase-gym backup {host.destination}",
    ]


def sibling_destination(remote: str, name: str) -> str:
    return re.sub(r"[^/:]*/*$", "", remote) + name


def require_own_destination(host: RemoteHost, install: ServerInstall, remote: str) -> None:
    """Thinning a shared folder would delete the snapshots of the other library."""
    folders = host.capture(f"ls -d {shlex.quote(install.home)}/phrase-gym* 2>/dev/null || true")
    name = re.split(r"[/:]", remote.rstrip("/"))[-1]
    if name != install.folder and name in {Path(folder).name for folder in folders.splitlines()}:
        raise ServiceError(
            f"{remote} belongs to the library in {install.home}/{name}; "
            "choose another folder with --remote.",
        )
    replaced = host.capture(
        f"cat {shlex.quote(install.home)}/phrase-gym*/previous/{UNIT}.service 2>/dev/null || true",
    )
    for line in START_LINE.finditer(replaced):
        if line["data"] != install.data and line["remote"].rstrip("/") == remote.rstrip("/"):
            raise ServiceError(
                f"{remote} holds the backup of the previous library in {line['data']}; "
                "choose another folder with --remote.",
            )


def require_unused_destination(host: RemoteHost, install: ServerInstall, remote: str) -> None:
    """A replaced server leaves no trace of the library that wrote the snapshots found there."""
    name = re.split(r"[/:]", remote.rstrip("/"))[-1]
    current = (nightly_destination(host, install) or "").rstrip("/")
    # Only the default folder name can have been used by another library before.
    if remote.rstrip("/") == current or name == install.folder != DEFAULT_FOLDER:
        return
    names = host.capture(f"rclone lsf --files-only {shlex.quote(remote)}").splitlines()
    if any(SNAPSHOT_NAME.match(name) for name in names):
        raise ServiceError(
            f"{remote} already holds backups, perhaps of another library; "
            "choose another folder with --remote.",
        )


def install_backup(args: argparse.Namespace, folder: Path | None = None) -> str:
    folder = folder or deploy_folder()
    host = RemoteHost(args.host)
    live = live_install(host)
    if live is None:
        raise ServiceError("There is no Phrase Gym on the server yet; deploy it first.")
    remote = (
        args.remote
        or nightly_destination(host, live)
        or sibling_destination(recorded_destination(folder) or DEFAULT_REMOTE, live.folder)
    )
    require_own_destination(host, live, remote)
    require_openable(host, live, None)
    host.run(check_script(live, remote))
    require_unused_destination(host, live, remote)
    host.run(setup_script(live, remote))
    remember_destination(folder, remote)
    print("Making the first backup", flush=True)
    host.run(
        f"sudo systemctl start {UNIT}.service || {{\n"
        f"  sudo journalctl -u {UNIT} -n 20 --no-pager >&2; exit 1; }}\n"
        f"sudo journalctl -u {UNIT} -n 3 --no-pager -o cat",
    )
    return f"The library is backed up every night to {remote}"
