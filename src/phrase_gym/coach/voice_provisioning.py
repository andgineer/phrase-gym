import hashlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from phrase_gym.coach.paths import coach_data_dir
from phrase_gym.coach.piper_runtime import PIPER_VERSION, install_runtime, runtime_python
from phrase_gym.coach.voice_download import PinnedFile, download
from phrase_gym.coach.voice_file import (
    read_voice_file,
    voice_cache_dir,
    write_voice_file,
)
from phrase_gym.contracts.languages import LearningLanguage

VOICE_SOURCE = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
RUNTIME_DIR = f"piper-{PIPER_VERSION}"

Installer = Callable[[Path], Awaitable[Path]]
Downloader = Callable[[PinnedFile, Path], None]


@dataclass(frozen=True)
class PinnedVoice:
    language: str
    name: str
    folder: str
    source: str
    locale: str
    model_sha256: str
    model_size: int
    config_sha256: str
    config_size: int

    def files(self, cache: Path) -> tuple[tuple[PinnedFile, Path], tuple[PinnedFile, Path]]:
        base = f"{VOICE_SOURCE}/{self.source}/{self.name}.onnx"
        directory = cache / self.folder
        return (
            (PinnedFile(base, self.model_sha256, self.model_size), directory / f"{self.name}.onnx"),
            (
                PinnedFile(f"{base}.json", self.config_sha256, self.config_size),
                directory / f"{self.name}.onnx.json",
            ),
        )

    def entry(self, cache: Path) -> dict[str, str]:
        (model, model_path), (config, config_path) = self.files(cache)
        return {
            "model": str(model_path),
            "model_sha256": model.sha256,
            "config": str(config_path),
            "config_sha256": config.sha256,
            "voice": self.name,
            "locale": self.locale,
        }


PINNED_VOICES: dict[LearningLanguage, PinnedVoice] = {
    "en": PinnedVoice(
        language="English",
        name="en_US-ljspeech-medium",
        folder="ljspeech-medium",
        source="en/en_US/ljspeech/medium",
        locale="en-US",
        model_sha256="6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
        model_size=63_531_379,
        config_sha256="141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
        config_size=4_972,
    ),
    "de": PinnedVoice(
        language="German",
        name="de_DE-thorsten-medium",
        folder="thorsten-medium",
        source="de/de_DE/thorsten/medium",
        locale="de-DE",
        model_sha256="7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819",
        model_size=63_201_294,
        config_sha256="974adee790533adb273a1ac88f49027d2a1b8f0f2cf4905954a4791e79264e85",
        config_size=4_819,
    ),
}


def _missing(files: tuple[tuple[PinnedFile, Path], ...]) -> list[tuple[PinnedFile, Path]]:
    return [(pinned, path) for pinned, path in files if not _intact(path, pinned)]


def _intact(path: Path, pinned: PinnedFile) -> bool:
    if not path.is_file() or path.stat().st_size != pinned.size:
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == pinned.sha256


def announce_line(line: str) -> None:
    print(line, flush=True)


@dataclass
class VoiceProvisioner:
    voice_file: Path
    runtime_dir: Path = field(default_factory=lambda: coach_data_dir() / RUNTIME_DIR)
    cache_dir: Path = field(default_factory=voice_cache_dir)
    installer: Installer = install_runtime
    downloader: Downloader = download
    announce: Callable[[str], None] = announce_line

    async def provide(self, language: LearningLanguage) -> None:
        pinned = PINNED_VOICES.get(language)
        if pinned is None:
            return
        if not self.voice_file.exists():
            executable = await self._runtime()
            document: dict[str, Any] = {
                "executable": str(executable),
                "runtime_version": PIPER_VERSION,
                "voices": {},
            }
        else:
            document = read_voice_file(self.voice_file)
            if Path(document["executable"]) == runtime_python(self.runtime_dir):
                await self._runtime()
        entry = pinned.entry(self.cache_dir)
        current = document["voices"].get(language)
        if current is not None and current != entry:
            return
        self._fetch(pinned)
        if current is None:
            document["voices"][language] = entry
            write_voice_file(self.voice_file, document)

    async def _runtime(self) -> Path:
        executable = runtime_python(self.runtime_dir)
        if executable.is_file():
            return executable
        if self.runtime_dir.exists():
            raise RuntimeError(
                f"The Piper runtime folder {self.runtime_dir} is incomplete; "
                "remove it so Coach can install the runtime again",
            )
        self.announce(
            "Coach is installing its Piper speech runtime once; this card takes a few minutes.",
        )
        return await self.installer(self.runtime_dir)

    def _fetch(self, pinned: PinnedVoice) -> None:
        missing = _missing(pinned.files(self.cache_dir))
        if not missing:
            return
        megabytes = sum(file.size for file, _ in missing) / 1_000_000
        self.announce(
            f"Coach is downloading the {pinned.language} voice {pinned.name} "
            f"({megabytes:.0f} MB) once; this card takes longer.",
        )
        for file, path in missing:
            path.unlink(missing_ok=True)
            self.downloader(file, path)
