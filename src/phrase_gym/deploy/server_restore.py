import argparse
import tempfile
from pathlib import Path

from phrase_gym.deploy.archive_backup import ArchiveBackup
from phrase_gym.deploy.backup_record import deploy_folder, recorded_destination
from phrase_gym.deploy.backup_source import BackupSource
from phrase_gym.deploy.cloud_backup import CloudBackup
from phrase_gym.deploy.live_server import live_install
from phrase_gym.deploy.package_choice import add_package_options, chosen_package, require_package
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.restored_library import fetch_library
from phrase_gym.deploy.restored_server import RestoredBackup, install_restored
from phrase_gym.deploy.server_deploy import add_server_options, deployed_report, planned_install
from phrase_gym.deploy.server_switch import require_same_address
from phrase_gym.deploy.server_unit import ServerInstall
from phrase_gym.deploy.service import ServiceError


def add_restore_options(parser: argparse.ArgumentParser) -> None:
    add_server_options(parser)
    add_package_options(parser)
    parser.add_argument(
        "--from",
        dest="source",
        metavar="BACKUP",
        help="rclone folder of the nightly backup, for example yandex:Backup/phrase-gym, or a "
        ".tar.gz archive with the database and audio (default: the folder that this computer "
        "last set up)",
    )
    parser.add_argument("--date", help="Backup to restore, as listed (default: the newest)")
    parser.add_argument(
        "--replace-library",
        action="store_true",
        help="Confirm that the backup may take the place of the library on the server",
    )


def open_backup(named: str | None) -> BackupSource:
    if not named:
        raise ServiceError(
            "This computer does not know where the backup is. Name its cloud folder or a "
            "downloaded archive, for example --from yandex:Backup/phrase-gym.",
        )
    path = Path(named).expanduser()
    if path.is_file():
        return ArchiveBackup(path)
    if ":" not in named or path.drive:
        raise ServiceError(
            f"{named} is neither an archive file nor an rclone folder such as "
            "yandex:Backup/phrase-gym.",
        )
    return CloudBackup(named)


def require_confirmation(args: argparse.Namespace, live: ServerInstall, date: str) -> None:
    if not args.replace_library:
        raise ServiceError(
            f"{args.host} already has a library, in {live.data}. Nothing was changed.\n"
            f"The restored library will be as it was in the backup of {date}: later practice, "
            "recordings and phrases will be missing from it. The present library stays on the "
            "server unchanged.\n"
            "If Phrase Gym still opens, open it on every device first and let recordings finish "
            "uploading, because the server cannot see those that wait in a browser.\n"
            "Then repeat the command with --replace-library.",
        )


def restore_server(args: argparse.Namespace, folder: Path | None = None) -> str:
    folder = folder or deploy_folder()
    source = open_backup(args.source or recorded_destination(folder))
    date = source.choose(args.date)
    print(f"Available backups: {', '.join(source.dates)}", flush=True)
    print(f"Chosen backup: {date}", flush=True)
    require_package(args)
    host = RemoteHost(args.host)
    live = live_install(host)
    if live:
        require_confirmation(args, live, date)
    with (
        chosen_package(args) as wheel,
        tempfile.TemporaryDirectory(prefix="phrase-gym-restore-") as workspace,
    ):
        target = planned_install(host, args, wheel)
        if live:
            require_same_address(live, target)
        library = fetch_library(source, date, Path(workspace), wheel)
        backup = RestoredBackup(library, date, source.remote)
        install, notes = install_restored(host, backup, wheel, target, folder)
    return deployed_report(install, [f"The library is restored from the backup of {date}", *notes])
