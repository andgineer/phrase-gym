import argparse
import base64
import shlex
from importlib.resources import files

from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME

SCRIPT_PATH = "/usr/local/bin/phrase-gym-backup"
UNIT = "phrase-gym-backup"


def add_backup_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("host", help="SSH destination, for example ubuntu@203.0.113.10")
    parser.add_argument(
        "--remote",
        default="yandex:Backup/phrase-gym",
        help="rclone folder for the database snapshots and audio (default: %(default)s)",
    )


def service_unit(user: str, home: str, remote: str) -> str:
    return f"""\
[Unit]
Description=Back up the Phrase Gym library
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User={user}
ExecStart={SCRIPT_PATH} {home}/phrase-gym/data {remote}
Nice=19
IOSchedulingClass=idle
MemoryHigh=150M
MemoryMax=200M
TimeoutStartSec=3h
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths={home}/phrase-gym/data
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


def check_script(remote: str) -> str:
    return f"""\
test -s "$HOME/phrase-gym/data/{DATABASE_NAME}" || {{
  echo "There is no Phrase Gym library on the server yet; deploy it first." >&2; exit 1; }}
for tool in rclone zstd python3; do
  command -v $tool >/dev/null || {{ echo "Install $tool on the server first." >&2; exit 1; }}
done
rclone lsd {shlex.quote(remote.partition(":")[0] + ":")} >/dev/null || {{
  echo "rclone on the server cannot open {shlex.quote(remote)}; configure it first." >&2; exit 1; }}
"""


def write_root_file(path: str, content: str, mode: str) -> str:
    encoded = base64.b64encode(content.encode()).decode()
    return f"echo {encoded} | base64 -d | sudo tee {path} >/dev/null\nsudo chmod {mode} {path}\n"


def install_backup(args: argparse.Namespace) -> str:
    host = RemoteHost(args.host)
    host.run(check_script(args.remote))
    user, home = host.capture('id -un; echo "$HOME"').splitlines()
    job = files("phrase_gym.deploy").joinpath("backup_job.py").read_text(encoding="utf-8")
    host.run(
        write_root_file(SCRIPT_PATH, job, "755")
        + write_root_file(
            f"/etc/systemd/system/{UNIT}.service",
            service_unit(user, home, args.remote),
            "644",
        )
        + write_root_file(f"/etc/systemd/system/{UNIT}.timer", TIMER, "644")
        + f"sudo systemctl daemon-reload\nsudo systemctl enable --quiet --now {UNIT}.timer\n",
    )
    print("Making the first backup", flush=True)
    host.run(
        f"sudo systemctl start {UNIT}.service || {{\n"
        f"  sudo journalctl -u {UNIT} -n 20 --no-pager >&2; exit 1; }}\n"
        f"sudo journalctl -u {UNIT} -n 3 --no-pager -o cat",
    )
    return f"The library is backed up every night to {args.remote}"
