import argparse
import shlex
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from phrase_gym.deploy.library_move import move_library
from phrase_gym.deploy.live_server import live_install, server_file
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import (
    BACKUP_FILES,
    TIMER_UNIT,
    destination_script,
    nightly_destination,
    nightly_script,
    remember_destination,
    sibling_destination,
)
from phrase_gym.deploy.server_release import (
    back_up_database,
    health_script,
    install_release,
    reachable_from_here,
    start_script,
)
from phrase_gym.deploy.server_unit import SERVICE_NAME, UNIT_PATH, ServerInstall, parse_unit
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import publish_route

SYSTEM_FILES = (*BACKUP_FILES, (UNIT_PATH, "644"))


# There from before the switch until a finished return, so a repeated return cannot go further back.
UNFINISHED = "unfinished-rollback"


def previous_file(install: ServerInstall, path: str) -> str:
    return f"{install.root}/previous/{Path(path).name}"


def save_script(install: ServerInstall) -> str:
    copies = [
        f"if [ -f {path} ]; then cp {path} {shlex.quote(previous_file(install, path))}; fi\n"
        for path, _ in SYSTEM_FILES
    ]
    return (
        f"mkdir {shlex.quote(f'{install.root}/previous')}\n"
        + "".join(copies)
        + f"touch {shlex.quote(previous_file(install, UNFINISHED))}\n"
    )


def restore_script(install: ServerInstall) -> str:
    lines = [
        f"sudo systemctl disable --quiet --now {TIMER_UNIT} 2>/dev/null || true",
    ]
    for path, mode in BACKUP_FILES:
        saved = shlex.quote(previous_file(install, path))
        lines.append(
            f"if [ -f {saved} ]; then sudo install -m {mode} {saved} {path}; "
            f"else sudo rm -f {path}; fi",
        )
    timer = shlex.quote(previous_file(install, TIMER_UNIT))
    # The service file goes last: once it is back, the live installation has no predecessor.
    lines += [
        "sudo systemctl daemon-reload",
        f"if [ -f {timer} ]; then sudo systemctl enable --quiet --now {TIMER_UNIT}; fi",
        f"sudo install -m 644 {shlex.quote(previous_file(install, UNIT_PATH))} {UNIT_PATH}",
        "sudo systemctl daemon-reload",
        f"sudo systemctl restart {SERVICE_NAME}",
    ]
    return "\n".join(lines) + "\n"


def unfinished_rollback(host: RemoteHost, live: ServerInstall) -> ServerInstall | None:
    """The installation whose switch or rollback stopped with its predecessor already live."""
    markers = host.capture(
        f"ls -d {shlex.quote(live.home)}/phrase-gym*/previous/{UNFINISHED} 2>/dev/null || true",
    )
    for marker in markers.splitlines():
        left = replace(live, folder=Path(marker).parent.parent.name)
        if parse_unit(server_file(host, previous_file(left, UNIT_PATH))) == live:
            return left
    return None


def restore_previous(
    host: RemoteHost,
    install: ServerInstall,
    folder: Path,
) -> tuple[ServerInstall, str | None]:
    previous = parse_unit(server_file(host, previous_file(install, UNIT_PATH)))
    if previous is None:
        raise ServiceError(f"{install.root} has no previous installation to return to.")
    host.run(restore_script(install))
    destination = nightly_destination(host, previous)
    remember_destination(folder, destination)
    host.run(health_script(previous))
    # Nothing may fail after this: without the marker, a repeat would go one installation further.
    with suppress(ServiceError):
        host.run(f"rm -f {shlex.quote(previous_file(install, UNFINISHED))}")
    return previous, destination


@contextmanager
def discarded_on_failure(host: RemoteHost, install: ServerInstall) -> Iterator[None]:
    try:
        yield
    except BaseException:
        print("Removing the unfinished copy; the running service was not touched", flush=True)
        try:
            host.run(f"rm -rf {shlex.quote(install.root)}")
        except ServiceError:
            print(f"Remove {install.root} on the server yourself", flush=True)
        raise


@contextmanager
def restored_on_failure(host: RemoteHost, install: ServerInstall, folder: Path) -> Iterator[None]:
    try:
        yield
    except BaseException as error:
        reason = str(error) or type(error).__name__
        print("The new installation failed; returning to the previous one", flush=True)
        try:
            previous, _ = restore_previous(host, install, folder)
        except ServiceError as failure:
            raise ServiceError(
                f"The switch failed ({reason}) and the previous installation did not come back "
                f"({failure}). Run phrase-gym deploy with --rollback to try again.",
            ) from error
        raise ServiceError(
            f"The switch failed: {reason} Phrase Gym {previous.version} runs again with its own "
            f"library in {previous.data}. The failed copy stays in {install.root}.",
        ) from error


def switch_library(
    host: RemoteHost,
    args: argparse.Namespace,
    target: ServerInstall,
    folder: Path,
) -> tuple[ServerInstall, list[str]]:
    live = live_install(host)
    if live is None:
        raise ServiceError("The server has no Phrase Gym to switch; deploy with --library.")
    if (live.origin, live.port) != (target.origin, target.port):
        raise ServiceError(
            f"Phrase Gym runs at {live.origin} on port {live.port}; repeat with the matching "
            "--https-port and --port to keep that address.",
        )
    install = replace(target, folder=f"phrase-gym-{datetime.now().astimezone():%Y%m%d-%H%M%S}")
    former = nightly_destination(host, live)
    destination = sibling_destination(former, install.folder) if former else None
    answered = reachable_from_here(live)
    with discarded_on_failure(host, install):
        if destination:
            host.run(destination_script(destination))
        install_release(host, install, args.wheel)
        backup = back_up_database(host, install, live.data, folder / "backups")
        print(f"Database backup: {backup}", flush=True)
        print(f"Copying the library from {args.switch_library}", flush=True)
        copied = move_library(host, install, args.switch_library)
        print(f"Copied and checked {copied}", flush=True)
        host.run(save_script(install))
    print("Switching the service", flush=True)
    with restored_on_failure(host, install, folder):
        host.run(start_script(install))
        host.run(health_script(install))
        publish_route(host, args.https_port, install.port)
        if answered and not reachable_from_here(install):
            raise ServiceError(f"{install.origin} stopped answering.")
        if destination:
            host.run(nightly_script(install, destination))
            remember_destination(folder, destination)
    return install, [
        f"The previous installation stays in {live.root}. Return to it with: "
        f"phrase-gym deploy {args.host} --rollback",
        f"The nightly backup now goes to {destination}; {former} keeps the previous library. "
        f"The first backup is running, and phrase-gym backup {args.host} shows its result."
        if destination
        else f"No nightly backup is set up; run phrase-gym backup {args.host}",
    ]


def roll_back(host: RemoteHost, folder: Path) -> str:
    live = live_install(host)
    if live is None:
        raise ServiceError("The server has no Phrase Gym to roll back.")
    left = unfinished_rollback(host, live) or live
    print(f"Returning from {left.root} to the previous installation", flush=True)
    previous, destination = restore_previous(host, left, folder)
    return "\n".join(
        [
            f"Phrase Gym {previous.version} runs at {previous.origin} with its library in "
            f"{previous.data}",
            f"The nightly backup goes to {destination}" if destination else "No nightly backup",
            f"The newer library stays in {left.data}",
            f"Coach on this computer needs phrase-gym {previous.version} again",
        ],
    )
