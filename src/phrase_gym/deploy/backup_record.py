"""Which cloud folder holds the live library's backup, as noted on the learner's computer."""

from pathlib import Path

from platformdirs import user_data_path


def deploy_folder() -> Path:
    return user_data_path("phrase-gym-deploy")


def record_path(folder: Path) -> Path:
    return folder / "backup-destination"


def recorded_destination(folder: Path) -> str | None:
    path = record_path(folder)
    return (path.read_text(encoding="utf-8").strip() or None) if path.is_file() else None


def remember_destination(folder: Path, remote: str | None) -> None:
    """The learner's own job that copies the backup to this computer reads this file."""
    path = record_path(folder)
    if remote is None:
        path.unlink(missing_ok=True)
        return
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(f"{remote}\n", encoding="utf-8")
