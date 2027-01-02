import argparse
import os
import sys
from pathlib import Path

import uvicorn

from phrase_gym.contracts.private_origin import tailscale_host
from phrase_gym.deploy.library_check import add_check_options, check_library
from phrase_gym.deploy.server_backup import add_backup_options, install_backup
from phrase_gym.deploy.server_deploy import add_deploy_options, deploy_server
from phrase_gym.deploy.server_restore import add_restore_options, restore_server
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import library_path, version_text
from phrase_gym.server.storage import DATABASE_NAME, UnsupportedSchemaError, require_compatible

SHUTDOWN_SECONDS = 3


def run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.host not in {"127.0.0.1", "localhost"}:
        parser.error("Phrase Gym only listens on loopback")
    if args.tailscale_origin:
        try:
            tailscale_host(args.tailscale_origin)
        except ValueError as error:
            parser.error(str(error))
        os.environ["PHRASE_GYM_TAILSCALE_ORIGIN"] = args.tailscale_origin
    if args.data_dir:
        os.environ["PHRASE_GYM_DATA_DIR"] = str(args.data_dir.resolve())
    else:
        os.environ.setdefault("PHRASE_GYM_DATA_DIR", str(library_path()))
    data_dir = Path(os.environ["PHRASE_GYM_DATA_DIR"])
    try:
        require_compatible(data_dir)
    except UnsupportedSchemaError as error:
        parser.exit(2, f"phrase-gym: {error}\n")
    print(f"Phrase Gym data folder: {data_dir} (database {DATABASE_NAME})", flush=True)
    uvicorn.run(
        "phrase_gym.server.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        # A waiting Coach request would otherwise hold Ctrl+C for its whole wait.
        timeout_graceful_shutdown=SHUTDOWN_SECONDS,
    )


def main() -> None:
    # The raw formatter keeps the --version line whole for scripts that read it.
    parser = argparse.ArgumentParser(
        description="Phrase Gym commands",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=version_text("phrase-gym"))
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="Run the local server")
    run_parser.add_argument("--host", default="127.0.0.1")
    run_parser.add_argument("--port", type=int, default=8000)
    run_parser.add_argument("--data-dir", type=Path)
    run_parser.add_argument("--tailscale-origin", type=str)
    add_deploy_options(
        commands.add_parser("deploy", help="Install or upgrade the server on a private machine"),
    )
    add_backup_options(
        commands.add_parser("backup", help="Back up the deployed server's library every night"),
    )
    add_restore_options(
        commands.add_parser("restore", help="Bring a backup back to the deployed server"),
    )
    add_check_options(
        commands.add_parser("check-library", help="Check the database and all its audio"),
    )
    args = parser.parse_args()
    if args.command == "run":
        run(args, run_parser)
        return
    actions = {
        "deploy": deploy_server,
        "backup": install_backup,
        "restore": restore_server,
        "check-library": check_library,
    }
    try:
        print(actions[args.command](args))
    except ServiceError as error:
        sys.exit(f"phrase-gym {args.command}: {error}")


if __name__ == "__main__":
    main()
