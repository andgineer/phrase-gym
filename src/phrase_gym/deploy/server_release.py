import base64
import json
import os
import shlex
import urllib.request
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import IO

from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import (
    DATABASE_NAME,
    SERVICE_NAME,
    UNIT_PATH,
    ServerInstall,
    server_unit,
)
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import publish_route

PYTHON_VERSION = "3.13"
HEALTH_SECONDS = 60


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


def snapshot_script(install: ServerInstall, data: str) -> str:
    """Copies through SQLite, because a plain copy of a live database misses its journal."""
    database = shlex.quote(f"{data}/{DATABASE_NAME}")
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
echo {unit} | base64 -d | sudo tee {UNIT_PATH} >/dev/null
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


def start_healthy(host: RemoteHost, install: ServerInstall) -> None:
    host.run(start_script(install))
    host.run(health_script(install))


def start_release(host: RemoteHost, install: ServerInstall) -> None:
    start_healthy(host, install)
    publish_route(host, install.origin, install.port)


def answers_on_server(host: RemoteHost, install: ServerInstall) -> bool:
    answer = host.capture(
        f"curl -fsS --max-time 5 http://127.0.0.1:{install.port}/api/health 2>/dev/null || true",
    )
    return f'"version":"{install.version}"' in answer


def prune_script(install: ServerInstall) -> str:
    return (
        f"find {shlex.quote(install.releases)} -mindepth 1 -maxdepth 1 "
        f"! -name {shlex.quote(install.version)} -exec rm -rf {{}} +"
    )


def back_up_database(
    host: RemoteHost,
    install: ServerInstall,
    data: str,
    folder: Path,
) -> Path | None:
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / f"phrase-gym-{datetime.now().astimezone():%Y%m%d-%H%M%S}.sqlite3"
    try:
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as output:
            host.download(snapshot_script(install, data), output)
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


def install_release(host: RemoteHost, install: ServerInstall, wheel: Path | None) -> None:
    print(f"Installing phrase-gym {install.version}", flush=True)
    if wheel:
        content = wheel.read_bytes()
        host.upload(receive_wheel_script(install, wheel), partial(_send, content=content))
    host.run(install_script(install, wheel))
