import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from phrase_gym.coach.paths import coach_models_dir
from phrase_gym.coach.voice_download import PinnedFile, download, verified_file


@dataclass(frozen=True)
class VoiceModel:
    name: str
    voice: str
    prefix: str
    repository: str
    revision: str
    manifest: Path
    fetch: Callable[[PinnedFile, Path], None] = download

    @property
    def folder(self) -> str:
        return f"{self.prefix}-{self.revision}"

    @property
    def directory(self) -> Path:
        return coach_models_dir() / self.folder

    def provide(self) -> Path:
        directory = self.directory
        files = {
            Path(name): PinnedFile(
                f"https://huggingface.co/{self.repository}/resolve/{self.revision}/{name}",
                details["sha256"],
                details["size"],
            )
            for name, details in json.loads(self.manifest.read_text(encoding="utf-8")).items()
        }
        if directory.exists():
            self._verify(directory, files)
            return directory

        megabytes = sum(file.size for file in files.values()) / 1_000_000
        print(f"Coach is downloading the {self.voice} ({megabytes:.0f} MB) once.", flush=True)
        directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory.parent, prefix=f".{self.prefix}-") as temp:
            staging = Path(temp) / "model"
            staging.mkdir()
            for path, pinned in files.items():
                self.fetch(pinned, staging / path)
            self._verify(staging, files)
            try:
                staging.rename(directory)
            except OSError:
                # A concurrent Coach can publish the same verified revision first.
                if not directory.is_dir():
                    raise
                self._verify(directory, files)
        return directory

    def _verify(self, directory: Path, files: dict[Path, PinnedFile]) -> None:
        entries = list(directory.rglob("*"))
        if (
            any(path.is_symlink() for path in (directory, *entries))
            or {path.relative_to(directory) for path in entries if path.is_file()} != files.keys()
            or not all(verified_file(directory / path, pinned) for path, pinned in files.items())
        ):
            raise RuntimeError(
                f"{self.name} model files failed verification in {directory}. "
                "Remove that folder and retry to download verified files.",
            )
