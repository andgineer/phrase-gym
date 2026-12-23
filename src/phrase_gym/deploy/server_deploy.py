import argparse
import base64
import json
import os
import shlex
import urllib.request
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import IO

from platformdirs import user_data_path

from phrase_gym.__about__ import __version__
from phrase_gym.deploy.library_move import move_library, require_no_library
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME, SERVICE_NAME, ServerInstall, server_unit
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import check_route, machine_origin, publish_route
from phrase_gym.installation import source_checkout

PYTHON_VERSION = "3.13"
HEALTH_SECONDS = 60


def add_deploy_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("host", help="SSH destination, for example ubuntu@203.0.113.10")
    parser.add_argument(
        "--https-port",
        type=int,
        default=8443,
        help="Tailscale HTTPS port of the private address (default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8020,
        help="Loopback port on the server (default: %(default)s)",
    )
    parser.add_argument(
        "--wheel",
        type=Path,
        help="Deploy this package file instead of the published release",
    )
    parser.add_argument(
        "--library",
        type=Path,
        help="Data folder on this computer to copy to a server that has no library yet",
    )


def wheel_version(wheel: Path) -> str:
    name, _, rest = wheel.name.partition("-")
    if name != "phrase_gym" or wheel.suffix != ".whl" or not wheel.is_file():
        raise ServiceError(f"{wheel} is not a phrase-gym package file (phrase_gym-….whl).")
    return rest.partition("-")[0]


def receive_wheel_script(install: ServerInstall, wheel: Path) -> str:
    folder = shlex.quote(f"{install.root}/package")
    return f"""\
rm -rf {folder}
mkdir -p {folder}
cat > {folder}/{shlex.quote(wheel.name)}
"""


def install_script(install: ServerInstall, wheel: Path | None = None) -> str:
    package = (
        shlex.quote(f"{install.root}/package/{wheel.name}")
        if wheel
        else f"phrase-gym=={install.version}"
    )
    # A rebuilt package file may keep its version, which pip would otherwise treat as installed.
    fresh = "--reinstall-package" if wheel else "--refresh-package"
    return f"""\
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
mkdir -p {shlex.quote(install.releases)}
install -d -m 700 {shlex.quote(install.data)}
export UV_PYTHON_INSTALL_DIR={shlex.quote(f"{install.root}/python")}
uv venv --quiet --allow-existing --managed-python --python {PYTHON_VERSION} \
{shlex.quote(install.release)}
uv pip install --compile-bytecode {fresh} phrase-gym \
--python {shlex.quote(f"{install.release}/bin/python")} {package}
"""


def snapshot_script(install: ServerInstall) -> str:
    """Copies through SQLite, because a plain copy of a live database misses its journal."""
    database = shlex.quote(f"{install.data}/{DATABASE_NAME}")
    return f"""\
if [ ! -s {database} ]; then exit 0; fi
SNAP=$(mktemp)
trap 'rm -f "$SNAP"' EXIT
{shlex.quote(f"{install.release}/bin/python")} -c '
import sqlite3, sys
sqlite3.connect(sys.argv[1]).backup(sqlite3.connect(sys.argv[2]))
' {database} "$SNAP"
cat "$SNAP"
"""


def start_script(install: ServerInstall) -> str:
    unit = base64.b64encode(server_unit(install).encode()).decode()
    return f"""\
echo {unit} | base64 -d | sudo tee /etc/systemd/system/{SERVICE_NAME}.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --quiet {SERVICE_NAME}
sudo systemctl restart {SERVICE_NAME}
"""


def health_script(install: ServerInstall) -> str:
    # The version check also rejects another app answering on the same port.
    return f"""\
while [ $SECONDS -lt {HEALTH_SECONDS} ]; do
  out=$(curl -fsS --max-time 5 http://127.0.0.1:{install.port}/api/health 2>&1) || true
  case "$out" in *'"version":"{install.version}"'*) exit 0 ;; esac
  sleep 1
done
echo "Phrase Gym did not start within {HEALTH_SECONDS} s; last answer: $out" >&2
sudo journalctl -u {SERVICE_NAME} -n 30 --no-pager >&2
exit 1
"""


def prune_script(install: ServerInstall) -> str:
    return (
        f"find {shlex.quote(install.releases)} -mindepth 1 -maxdepth 1 "
        f"! -name {shlex.quote(install.version)} -exec rm -rf {{}} +"
    )


def back_up_database(host: RemoteHost, install: ServerInstall, folder: Path) -> Path | None:
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / f"phrase-gym-{datetime.now().astimezone():%Y%m%d-%H%M%S}.sqlite3"
    try:
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as output:
            host.download(snapshot_script(install), output)
    except ServiceError:
        path.unlink()
        raise
    if path.stat().st_size:
        return path
    path.unlink()
    return None


def reachable_from_here(install: ServerInstall) -> bool:
    try:
        with urllib.request.urlopen(f"{install.origin}/api/health", timeout=30) as response:  # noqa: S310
            return json.load(response).get("version") == install.version
    except (OSError, ValueError):
        return False


def _send(output: IO[bytes], content: bytes) -> None:
    output.write(content)


def deploy_server(args: argparse.Namespace, backups: Path | None = None) -> str:
    version = wheel_version(args.wheel) if args.wheel else __version__
    host = RemoteHost(args.host)
    print(f"Checking {args.host}", flush=True)
    user, home = host.capture('id -un; echo "$HOME"').splitlines()
    origin = machine_origin(host, args.https_port)
    check_route(host, origin, args.https_port, args.port)
    install = ServerInstall(user, home, version, args.port, origin)
    if args.library:
        require_no_library(host, install)
    if source_checkout() and not args.wheel:
        print("Only the published release is deployed, not this source checkout.", flush=True)
    print(f"Installing phrase-gym {version}", flush=True)
    if args.wheel:
        content = args.wheel.read_bytes()
        host.upload(receive_wheel_script(install, args.wheel), partial(_send, content=content))
    host.run(install_script(install, args.wheel))
    folder = backups or user_data_path("phrase-gym-deploy") / "backups"
    backup = back_up_database(host, install, folder)
    print(f"Database backup: {backup or 'none, the server has no library yet'}", flush=True)
    if args.library:
        print(f"Copying the library from {args.library}", flush=True)
        print(f"Copied {move_library(host, install, args.library)}", flush=True)
    print("Starting the service", flush=True)
    host.run(start_script(install))
    host.run(health_script(install))
    publish_route(host, args.https_port, args.port)
    host.run(prune_script(install))
    lines = [
        f"Phrase Gym {version} runs at {origin}",
        f"Connect Coach on this computer: phrase-gym-coach install --url {origin}",
    ]
    if args.library:
        lines.append(
            f"From now on practise only at that address; {args.library} stays as a fallback copy.",
        )
    if not reachable_from_here(install):
        lines.append(
            "This computer cannot open that address. Check that Tailscale is connected here "
            "and allows access to the server.",
        )
    return "\n".join(lines)
