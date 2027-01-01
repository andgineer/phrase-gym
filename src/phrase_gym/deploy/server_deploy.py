import argparse
import tempfile
from pathlib import Path

from phrase_gym.deploy.checkout_package import build_ref
from phrase_gym.deploy.library_move import move_library, require_no_library
from phrase_gym.deploy.live_server import live_install, require_openable
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import deploy_folder, uncovered_note
from phrase_gym.deploy.server_release import (
    back_up_database,
    health_script,
    install_release,
    prune_script,
    reachable_from_here,
    start_script,
    wheel_version,
)
from phrase_gym.deploy.server_switch import roll_back, switch_library
from phrase_gym.deploy.server_unit import DEFAULT_FOLDER, ServerInstall
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import check_route, machine_origin, publish_route
from phrase_gym.installation import __version__, source_checkout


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
    package = parser.add_mutually_exclusive_group()
    package.add_argument(
        "--ref",
        help="Build and deploy this version tag or commit of the source checkout; an install "
        "from source always needs it",
    )
    package.add_argument(
        "--wheel",
        type=Path,
        help="Deploy this package file instead of the published release",
    )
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
    args: argparse.Namespace,
    install: ServerInstall,
    folder: Path,
) -> list[str]:
    install_release(host, install, args.wheel)
    backup = back_up_database(host, install, install.data, folder / "backups")
    print(f"Database backup: {backup or 'none, the server has no library yet'}", flush=True)
    if args.library:
        print(f"Copying the library from {args.library}", flush=True)
        print(f"Copied {move_library(host, install, args.library)}", flush=True)
    print("Starting the service", flush=True)
    host.run(start_script(install))
    host.run(health_script(install))
    publish_route(host, args.https_port, args.port)
    host.run(prune_script(install))
    notes = uncovered_note(host, install)
    if args.library:
        notes.append(
            f"From now on practise only at that address; {args.library} stays as a fallback copy.",
        )
    return notes


def require_published() -> None:
    if checkout := source_checkout():
        raise ServiceError(
            f"Phrase Gym is installed from source in {checkout}. Name the version to deploy: "
            "--ref v1.2.3 for a release, --ref HEAD for the latest commit, or any commit hash.",
        )
    if "+" in __version__:
        raise ServiceError(
            f"Version {__version__} was built from source and is not on PyPI. Deploy its package "
            "file with --wheel.",
        )


def deploy_server(args: argparse.Namespace, folder: Path | None = None) -> str:
    folder = folder or deploy_folder()
    if args.switch_library and not args.uploads_finished:
        raise ServiceError(
            "The server cannot see recordings that still wait in a browser. Open Phrase Gym on "
            "every device, let the uploads finish, then repeat with --uploads-finished.",
        )
    if args.rollback or args.wheel:
        return deploy_package(args, folder)
    if not args.ref:
        require_published()
        return deploy_package(args, folder)
    checkout = source_checkout()
    if checkout is None:
        raise ServiceError("--ref builds from source, so it needs Phrase Gym installed with -e.")
    with tempfile.TemporaryDirectory(prefix="phrase-gym-package-") as build:
        args.wheel = build_ref(checkout, args.ref, Path(build))
        return deploy_package(args, folder)


def deploy_package(args: argparse.Namespace, folder: Path) -> str:
    version = wheel_version(args.wheel) if args.wheel else __version__
    host = RemoteHost(args.host)
    print(f"Checking {args.host}", flush=True)
    if args.rollback:
        return roll_back(host, folder)
    user, home = host.capture('id -un; echo "$HOME"').splitlines()
    origin = machine_origin(host, args.https_port)
    check_route(host, origin, args.https_port, args.port)
    live = live_install(host)
    live_folder = live.folder if live else DEFAULT_FOLDER
    install = ServerInstall(user, home, version, args.port, origin, live_folder)
    if args.library:
        require_no_library(host, install)
    if live and not args.switch_library:
        require_openable(host, live, args.wheel)
    if args.switch_library:
        install, notes = switch_library(host, args, install, folder)
    else:
        notes = upgrade(host, args, install, folder)
    lines = [
        f"Phrase Gym {version} runs at {origin}",
        f"Connect Coach on this computer: phrase-gym-coach install --url {origin}",
        *notes,
    ]
    if not reachable_from_here(install):
        lines.append(
            "This computer cannot open that address. Check that Tailscale is connected here "
            "and allows access to the server.",
        )
    return "\n".join(lines)
