"""Puts a restored library on the server, beside the library it replaces if there is one."""

import shlex
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from phrase_gym.deploy.backup_record import recorded_destination, remember_destination
from phrase_gym.deploy.library_move import move_library
from phrase_gym.deploy.live_server import live_install
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import (
    DEFAULT_REMOTE,
    destination_script,
    nightly_destination,
    nightly_script,
    sibling_destination,
)
from phrase_gym.deploy.server_release import back_up_database, install_release, start_healthy
from phrase_gym.deploy.server_switch import (
    beside,
    discarded_on_failure,
    return_note,
    switch_service,
)
from phrase_gym.deploy.server_unit import SERVICE_NAME, UNIT_PATH, ServerInstall
from phrase_gym.deploy.service import ServiceError
from phrase_gym.deploy.tailscale_route import publish_route


@dataclass(frozen=True)
class RestoredBackup:
    library: Path
    date: str
    remote: str | None


def own_destination(
    host: RemoteHost,
    known: str | None,
    install: ServerInstall,
) -> tuple[str, bool]:
    """A new folder beside the known one, and whether the server can write there."""
    destination = sibling_destination(known or DEFAULT_REMOTE, install.folder)
    try:
        host.run(destination_script(destination))
    except ServiceError:
        return destination, False
    return destination, True


def saved_copy_note(
    host: RemoteHost,
    install: ServerInstall,
    live: ServerInstall,
    folder: Path,
) -> str:
    """A damaged library is the reason to restore, so failing to copy it must not stop that."""
    try:
        saved = back_up_database(host, install, live.data, folder / "backups")
    except ServiceError:
        saved = None
    if saved:
        return f"A copy of the replaced database is on this computer: {saved}"
    return (
        "No copy of the replaced database could be made, because it is missing or cannot be read. "
        f"Its files stay on the server unchanged, in {live.data}"
    )


@contextmanager
def emptied_on_failure(host: RemoteHost, install: ServerInstall) -> Iterator[None]:
    try:
        yield
    except BaseException as error:
        reason = str(error) or type(error).__name__
        print("The restored library did not start; removing it from the server", flush=True)
        try:
            host.run(
                f"sudo systemctl disable --quiet --now {SERVICE_NAME} || true\n"
                f"sudo rm -f {UNIT_PATH}\n"
                "sudo systemctl daemon-reload\n"
                f"rm -rf {shlex.quote(install.root)}\n",
            )
        except ServiceError as failure:
            raise ServiceError(
                f"The restore failed ({reason}) and its copy in {install.root} could not be "
                f"removed ({failure}). Repeat the restore with --replace-library.",
            ) from error
        raise ServiceError(
            f"The restore failed: {reason} The server is without a library again, and the backup "
            "is unchanged.",
        ) from error


def publish_restored(host: RemoteHost, install: ServerInstall) -> None:
    """A failure may come after the address already opened, so the library is never removed here."""
    try:
        publish_route(host, install.origin, install.port)
    except BaseException as error:
        reason = str(error) or type(error).__name__
        raise ServiceError(
            f"The library is restored and runs on the server, in {install.data}, but opening its "
            f"private address was not confirmed: {reason} No nightly backup is set up yet. Repeat "
            "the restore with --replace-library to finish it.",
        ) from error


def start_nightly(host: RemoteHost, install: ServerInstall, destination: str) -> bool:
    try:
        host.run(nightly_script(install, destination))
    except ServiceError:
        return False
    return True


def backup_note(host: RemoteHost, destination: str, backup: RestoredBackup, *, works: bool) -> str:
    command = f"phrase-gym backup {host.destination}"
    if not works:
        return (
            "The nightly backup could not be set up, so this library has none that is known to "
            "work; see above. Check rclone on the server, then run: "
            f"{command} --remote {destination}"
        )
    kept = f"; {backup.remote} stays as it was" if backup.remote else ""
    return (
        f"The nightly backup now goes to {destination}{kept}. The first backup is running, and "
        f"{command} shows its result."
    )


def install_restored(
    host: RemoteHost,
    backup: RestoredBackup,
    wheel: Path | None,
    target: ServerInstall,
    folder: Path,
) -> tuple[ServerInstall, list[str]]:
    live = live_install(host)
    # A dated folder gives the nightly backup a name that no earlier library can have used.
    install = beside(target)
    notes = []
    with discarded_on_failure(host, install):
        recorded = recorded_destination(folder)
        known = (nightly_destination(host, live) if live else None) or backup.remote or recorded
        destination, works = own_destination(host, known, install)
        install_release(host, install, wheel)
        if live:
            notes.append(saved_copy_note(host, install, live, folder))
            print(notes[0], flush=True)
        print(f"Copying the library of {backup.date}", flush=True)
        print(f"Copied and checked {move_library(host, install, backup.library)}", flush=True)
    if live:
        switch_service(host, live, install, destination if works else None, folder)
        notes.append(return_note(host, live))
    else:
        print("Starting the service", flush=True)
        with emptied_on_failure(host, install):
            start_healthy(host, install)
        publish_restored(host, install)
        works = works and start_nightly(host, install, destination)
        if works:
            remember_destination(folder, destination)
    if not works and not recorded:
        remember_destination(folder, backup.remote)
    return install, [*notes, backup_note(host, destination, backup, works=works)]
