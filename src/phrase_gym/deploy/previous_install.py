"""Saves the installation that a switch replaces and returns to it."""

import shlex
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import replace
from pathlib import Path

from phrase_gym.deploy.backup_record import recorded_destination, remember_destination
from phrase_gym.deploy.live_server import live_install, server_file
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.server_backup import BACKUP_FILES, TIMER_UNIT, nightly_destination
from phrase_gym.deploy.server_release import answers_on_server, health_script
from phrase_gym.deploy.server_unit import SERVICE_NAME, UNIT_PATH, ServerInstall, parse_unit
from phrase_gym.deploy.service import ServiceError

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
    *,
    worked: bool = True,
) -> tuple[ServerInstall, str | None]:
    previous = parse_unit(server_file(host, previous_file(install, UNIT_PATH)))
    if previous is None:
        raise ServiceError(f"{install.root} has no previous installation to return to.")
    left = nightly_destination(host, install)
    host.run(restore_script(install))
    destination = nightly_destination(host, previous)
    recorded = recorded_destination(folder)
    # A record of any other folder may be the only trace of the backup that was being restored.
    if destination or (recorded and (recorded == left or recorded.endswith(install.folder))):
        remember_destination(folder, destination)
    try:
        host.run(health_script(previous))
    except ServiceError:
        if worked:
            raise
    # Nothing may fail after this: without the marker, a repeat would go one installation further.
    with suppress(ServiceError):
        host.run(f"rm -f {shlex.quote(previous_file(install, UNFINISHED))}")
    return previous, destination


@contextmanager
def restored_on_failure(
    host: RemoteHost,
    install: ServerInstall,
    folder: Path,
    *,
    worked: bool,
) -> Iterator[None]:
    try:
        yield
    except BaseException as error:
        reason = str(error) or type(error).__name__
        print("The new installation failed; returning to the previous one", flush=True)
        try:
            previous, _ = restore_previous(host, install, folder, worked=worked)
            works = worked or answers_on_server(host, previous)
        except ServiceError as failure:
            raise ServiceError(
                f"The switch failed ({reason}) and the previous installation did not come back "
                f"({failure}). Run phrase-gym deploy with --rollback to try again.",
            ) from error
        outcome = (
            f"runs again with its own library in {previous.data}."
            if works
            else f"is back in place with its own library in {previous.data}, but it does not "
            "answer. It did not answer before the switch either."
        )
        raise ServiceError(
            f"The switch failed: {reason} Phrase Gym {previous.version} {outcome} "
            f"The failed copy stays in {install.root}.",
        ) from error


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
