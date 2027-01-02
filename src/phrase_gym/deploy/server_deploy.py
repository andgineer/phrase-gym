import argparse
from dataclasses import replace
from pathlib import Path

from phrase_gym.deploy.backup_record import deploy_folder
from phrase_gym.deploy.library_move import move_library, require_no_library
from phrase_gym.deploy.live_server import live_install, require_openable
from phrase_gym.deploy.package_choice import (
    add_package_options,
    chosen_package,
    package_version,
)
from phrase_gym.deploy.previous_install import roll_back
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import uncovered_note
from phrase_gym.deploy.server_release import (
    back_up_database,
    install_release,
    prune_script,
    reachable_from_here,
    start_release,
)
from phrase_gym.deploy.server_switch import switch_library
from phrase_gym.deploy.server_unit import ServerInstall
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import check_route, machine_origin


def add_server_options(parser: argparse.ArgumentParser) -> None:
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


def add_deploy_options(parser: argparse.ArgumentParser) -> None:
    add_server_options(parser)
    add_package_options(parser)
    library = parser.add_mutually_exclusive_group()
    library.add_argument(
        "--library",
        type=Path,
        help="Data folder on this computer to copy to a server that has no library yet",
    )
    library.add_argument(
        "--switch-library",
        type=Path,
        help="Data folder on this computer to install beside the server's library and switch to",
    )
    library.add_argument(
        "--rollback",
        action="store_true",
        help="Return to the installation that the last --switch-library replaced",
    )
    parser.add_argument(
        "--uploads-finished",
        action="store_true",
        help="Confirm for --switch-library that every device has uploaded its recordings",
    )


def upgrade(
    host: RemoteHost,
    library: Path | None,
    wheel: Path | None,
    install: ServerInstall,
    folder: Path,
) -> list[str]:
    install_release(host, install, wheel)
    backup = back_up_database(host, install, install.data, folder / "backups")
    print(f"Database backup: {backup or 'none, the server has no library yet'}", flush=True)
    if library:
        print(f"Copying the library from {library}", flush=True)
        print(f"Copied {move_library(host, install, library)}", flush=True)
    print("Starting the service", flush=True)
    start_release(host, install)
    host.run(prune_script(install))
    notes = uncovered_note(host, install)
    if library:
        notes.append(
            f"From now on practise only at that address; {library} stays as a fallback copy.",
        )
    return notes


def planned_install(
    host: RemoteHost,
    args: argparse.Namespace,
    wheel: Path | None,
) -> ServerInstall:
    user, home = host.capture('id -un; echo "$HOME"').splitlines()
    origin = machine_origin(host, args.https_port)
    check_route(host, origin, args.https_port, args.port)
    return ServerInstall(user, home, package_version(wheel), args.port, origin)


def deployed_report(install: ServerInstall, notes: list[str]) -> str:
    lines = [
        f"Phrase Gym {install.version} runs at {install.origin}",
        f"Connect Coach on this computer: phrase-gym-coach install --url {install.origin}",
        *notes,
    ]
    if not reachable_from_here(install):
        lines.append(
            "This computer cannot open that address. Check that Tailscale is connected here "
            "and allows access to the server.",
        )
    return "\n".join(lines)


def deploy_server(args: argparse.Namespace, folder: Path | None = None) -> str:
    folder = folder or deploy_folder()
    if args.switch_library and not args.uploads_finished:
        raise ServiceError(
            "The server cannot see recordings that still wait in a browser. Open Phrase Gym on "
            "every device, let the uploads finish, then repeat with --uploads-finished.",
        )
    if args.rollback:
        print(f"Checking {args.host}", flush=True)
        return roll_back(RemoteHost(args.host), folder)
    with chosen_package(args) as wheel:
        return deploy_package(args, wheel, folder)


def deploy_package(args: argparse.Namespace, wheel: Path | None, folder: Path) -> str:
    host = RemoteHost(args.host)
    print(f"Checking {args.host}", flush=True)
    install = planned_install(host, args, wheel)
    live = live_install(host)
    if live:
        install = replace(install, folder=live.folder)
    if args.library:
        require_no_library(host, install)
    if live and not args.switch_library:
        require_openable(host, live, wheel)
    if args.switch_library:
        install, notes = switch_library(host, args.switch_library, wheel, install, folder)
    else:
        notes = upgrade(host, args.library, wheel, install, folder)
    return deployed_report(install, notes)
