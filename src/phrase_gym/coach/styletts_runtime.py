import json
import os
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from phrase_gym.coach.bounded_process import OutputLimitError, run_bounded
from phrase_gym.coach.paths import coach_data_dir, runtime_python
from phrase_gym.coach.speech_platform import styletts_build
from phrase_gym.coach.voice_download import PinnedFile, download, verified_file

MANIFEST = Path(__file__).with_name("styletts_wheels.json")
RUNTIME_FOLDER = "styletts2-serbian-1"
PIP = ["-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"]


def child_environment(home: Path) -> dict[str, str]:
    environment = {"PATH": os.defpath, "LANG": "C.UTF-8", "HOME": str(home)}
    if sys.platform == "win32":
        # Windows cannot open sockets, which asyncio needs on import, without SYSTEMROOT.
        environment |= {"SYSTEMROOT": os.environ["SYSTEMROOT"], "USERPROFILE": str(home)}
        environment |= {"TEMP": str(home), "TMP": str(home)}
    return environment


def _artifacts(manifest: Path) -> dict[str, dict[str, Any]]:
    """Each package's version and file for this platform; some packages serve only one."""
    build = styletts_build()
    packages: dict[str, dict[str, Any]] = json.loads(manifest.read_text(encoding="utf-8"))
    return {
        name: item | item.get("builds", {}).get(build, {})
        for name, item in packages.items()
        if "builds" not in item or build in item["builds"]
    }


async def _step(program: Path, args: list[str], cwd: Path) -> None:
    try:
        result = await run_bounded(
            program,
            args,
            cwd=cwd,
            environment=child_environment(cwd),
            timeout=900,
            stdout_limit=64 * 1024,
            stderr_limit=64 * 1024,
        )
    except (OSError, TimeoutError, OutputLimitError) as error:
        raise RuntimeError(
            "StyleTTS2 runtime setup failed. Check disk/network access and retry.",
        ) from error
    if result.returncode:
        detail = (result.stderr or result.stdout).decode(errors="replace")[-400:]
        raise RuntimeError(f"StyleTTS2 runtime setup failed. Retry the card. {detail}")


async def _verify(directory: Path, versions: dict[str, str]) -> Path:
    executable = runtime_python(directory)
    check = (
        "import importlib.metadata as m,json,sys; "
        "assert all(m.version(n)==v for n,v in json.loads(sys.argv[1]).items()); "
        "import torch,transformers,espeakng_loader,safetensors,scipy,soundfile,num2words"
    )
    try:
        await _step(executable, ["-I", "-B", "-c", check, json.dumps(versions)], directory)
    except RuntimeError as error:
        raise RuntimeError(
            f"StyleTTS2 runtime verification failed in {directory}. "
            "Remove that runtime folder and retry the card.",
        ) from error
    return executable


@dataclass
class StyleTTSRuntime:
    directory: Path = field(default_factory=lambda: coach_data_dir() / RUNTIME_FOLDER)
    manifest: Path = MANIFEST
    fetch: Callable[[PinnedFile, Path], None] = download

    async def provide(self) -> Path:
        artifacts = _artifacts(self.manifest)
        versions = {name: item["version"] for name, item in artifacts.items()}
        if self.directory.exists():
            return await _verify(self.directory, versions)
        print("Coach is installing its StyleTTS2 Serbian CPU runtime once.", flush=True)
        self.directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=self.directory.parent,
            # PyTorch's deepest files must fit in Windows' 260-character paths.
            prefix=".tts-",
        ) as temp:
            root = Path(temp)
            wheels, sources = [], []
            for item in artifacts.values():
                pinned = PinnedFile(item["url"], item["sha256"], item["size"])
                path = root / unquote(pinned.url.rsplit("/", 1)[1])
                self.fetch(pinned, path)
                if not verified_file(path, pinned) or path.is_symlink():
                    raise RuntimeError(
                        "StyleTTS2 runtime artifact checksum mismatch. Retry the card.",
                    )
                (wheels if path.suffix == ".whl" else sources).append(str(path))
            staging = root / "v"
            await _step(Path(sys.executable), ["-I", "-m", "venv", str(staging)], root)
            executable = runtime_python(staging)
            await _step(executable, [*PIP, "install", "--no-index", "--no-deps", *wheels], root)
            # docopt publishes only source; its pure Python build uses the pinned local build tools.
            if sources:
                await _step(
                    executable,
                    [*PIP, "install", "--no-index", "--no-deps", "--no-build-isolation", *sources],
                    root,
                )
            await _step(executable, [*PIP, "check"], root)
            await _verify(staging, versions)
            try:
                staging.rename(self.directory)
            except OSError:
                if not self.directory.is_dir():
                    raise
                return await _verify(self.directory, versions)
        return runtime_python(self.directory)
