import json
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from phrase_gym.coach.paths import coach_cache_dir
from phrase_gym.coach.voice_download import PinnedFile, download, verified_file

MODEL = "adlinga/styletts2-76m-serbian"
REVISION = "5b451e8a938f94b4c38b6158fc72be74c67a0a09"
MANIFEST = Path(__file__).with_name("styletts_model_files.json")


@dataclass
class StyleTTSModel:
    directory: Path = field(default_factory=lambda: coach_cache_dir() / f"styletts-{REVISION}")
    manifest: Path = MANIFEST
    fetch: Callable[[PinnedFile, Path], None] = download

    def provide(self) -> Path:
        files = {
            Path(name): PinnedFile(
                f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}",
                details["sha256"],
                details["size"],
            )
            for name, details in json.loads(self.manifest.read_text(encoding="utf-8")).items()
        }
        if self.directory.exists():
            self._verify(self.directory, files)
            return self.directory

        megabytes = sum(file.size for file in files.values()) / 1_000_000
        print(
            f"Coach is downloading the StyleTTS2 Serbian voice ({megabytes:.0f} MB) once.",
            flush=True,
        )
        self.directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.directory.parent, prefix=".styletts-") as temp:
            staging = Path(temp) / "model"
            staging.mkdir()
            for path, pinned in files.items():
                self.fetch(pinned, staging / path)
            self._verify(staging, files)
            try:
                staging.rename(self.directory)
            except OSError:
                # A concurrent Coach can publish the same verified revision first.
                if not self.directory.is_dir():
                    raise
                self._verify(self.directory, files)
        return self.directory

    @staticmethod
    def _verify(directory: Path, files: dict[Path, PinnedFile]) -> None:
        actual = {
            path.relative_to(directory)
            for path in directory.rglob("*")
            if path.is_file() or path.is_symlink()
        }
        if (
            directory.is_symlink()
            or any(p.is_symlink() for p in directory.rglob("*"))
            or actual != files.keys()
            or any(
                (directory / path).is_symlink() or not verified_file(directory / path, pinned)
                for path, pinned in files.items()
            )
        ):
            raise RuntimeError(
                f"StyleTTS2 model files failed verification in {directory}. "
                "Remove that cache folder and retry to download verified files.",
            )
