import shlex
import zipfile
from importlib.resources import files
from pathlib import Path

from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_unit import DATABASE_NAME, UNIT_PATH, ServerInstall, parse_unit
from phrase_gym.deploy.service import ServiceError

READ_SCHEMA = """
import os, sqlite3, sys
path = sys.argv[1]
if os.path.isfile(path) and os.path.getsize(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    print(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0])
"""


def server_file(host: RemoteHost, path: str) -> str:
    quoted = shlex.quote(path)
    return host.capture(f"if [ -f {quoted} ]; then cat {quoted}; fi")


def live_install(host: RemoteHost) -> ServerInstall | None:
    unit = server_file(host, UNIT_PATH)
    if not unit.strip():
        return None
    live = parse_unit(unit)
    if live is None:
        raise ServiceError(
            f"{UNIT_PATH} on the server does not look like one that phrase-gym deploy wrote, "
            "so the library in use is unknown. Nothing was changed.",
        )
    return live


def supported_schemas(wheel: Path | None) -> set[str]:
    package = zipfile.Path(wheel, "phrase_gym/") if wheel else files("phrase_gym")
    steps = package.joinpath("server", "schema").iterdir()
    return {str(int(step.name[:-4])) for step in steps if step.name.endswith(".sql")}


def require_openable(host: RemoteHost, live: ServerInstall, wheel: Path | None) -> None:
    python, database = f"{live.release}/bin/python", f"{live.data}/{DATABASE_NAME}"
    schema = host.capture(
        f"PYTHON={shlex.quote(python)}\n"
        '[ -x "$PYTHON" ] || PYTHON=python3\n'
        f'"$PYTHON" -c {shlex.quote(READ_SCHEMA)} {shlex.quote(database)}\n',
    ).strip()
    if schema and schema not in supported_schemas(wheel):
        raise ServiceError(
            f"This release cannot open the library in {live.data} (data schema {schema}), so "
            "nothing was changed. Use the matching Phrase Gym version, or install a rebuilt "
            "library beside it with phrase-gym deploy --switch-library.",
        )
