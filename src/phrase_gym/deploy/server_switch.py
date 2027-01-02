import shlex
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from phrase_gym.deploy.backup_record import remember_destination
from phrase_gym.deploy.library_move import move_library
from phrase_gym.deploy.live_server import live_install
from phrase_gym.deploy.previous_install import restored_on_failure, save_script
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import (
    destination_script,
    nightly_destination,
    nightly_script,
    remove_nightly_script,
    sibling_destination,
)
from phrase_gym.deploy.server_release import (
    answers_on_server,
    back_up_database,
    install_release,
    reachable_from_here,
    start_release,
)
from phrase_gym.deploy.server_unit import ServerInstall
from phrase_gym.deploy.service import ServiceError


@contextmanager
def discarded_on_failure(host: RemoteHost, install: ServerInstall) -> Iterator[None]:
    try:
        yield
    except BaseException:
        print("Removing the unfinished copy; the service was not touched", flush=True)
        try:
            host.run(f"rm -rf {shlex.quote(install.root)}")
        except ServiceError:
            print(f"Remove {install.root} on the server yourself", flush=True)
        raise


def require_same_address(live: ServerInstall, target: ServerInstall) -> None:
    if (live.origin, live.port) != (target.origin, target.port):
        raise ServiceError(
            f"Phrase Gym runs at {live.origin} on port {live.port}; repeat with the matching "
            "--https-port and --port to keep that address.",
        )


def beside(target: ServerInstall) -> ServerInstall:
    return replace(target, folder=f"phrase-gym-{datetime.now().astimezone():%Y%m%d-%H%M%S}")


def switch_service(
    host: RemoteHost,
    live: ServerInstall,
    install: ServerInstall,
    destination: str | None,
    folder: Path,
) -> None:
    with discarded_on_failure(host, install):
        worked, answered = answers_on_server(host, live), reachable_from_here(live)
        host.run(save_script(install))
    print("Switching the service", flush=True)
    with restored_on_failure(host, install, folder, worked=worked):
        start_release(host, install)
        if answered and not reachable_from_here(install):
            raise ServiceError(f"{install.origin} stopped answering.")
        host.run(nightly_script(install, destination) if destination else remove_nightly_script())
        if destination:
            remember_destination(folder, destination)


def return_note(host: RemoteHost, live: ServerInstall) -> str:
    return (
        f"The previous installation stays in {live.root}. Return to it with: "
        f"phrase-gym deploy {host.destination} --rollback"
    )


def switch_library(
    host: RemoteHost,
    library: Path,
    wheel: Path | None,
    target: ServerInstall,
    folder: Path,
) -> tuple[ServerInstall, list[str]]:
    live = live_install(host)
    if live is None:
        raise ServiceError("The server has no Phrase Gym to switch; deploy with --library.")
    require_same_address(live, target)
    install = beside(target)
    former = nightly_destination(host, live)
    destination = sibling_destination(former, install.folder) if former else None
    with discarded_on_failure(host, install):
        if destination:
            host.run(destination_script(destination))
        install_release(host, install, wheel)
        backup = back_up_database(host, install, live.data, folder / "backups")
        print(f"Database backup: {backup}", flush=True)
        print(f"Copying the library from {library}", flush=True)
        print(f"Copied and checked {move_library(host, install, library)}", flush=True)
    switch_service(host, live, install, destination, folder)
    return install, [
        return_note(host, live),
        f"The nightly backup now goes to {destination}; {former} keeps the previous library. "
        f"The first backup is running, and phrase-gym backup {host.destination} shows its result."
        if destination
        else f"No nightly backup is set up; run phrase-gym backup {host.destination}",
    ]
