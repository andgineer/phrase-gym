import hashlib
import os
import tempfile
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from typing import IO

CHUNK_BYTES = 1024 * 1024
SOCKET_TIMEOUT = 30.0
DEADLINE_SECONDS = 600.0

Opener = Callable[[str, float], IO[bytes]]


class DownloadError(RuntimeError):
    pass


@dataclass(frozen=True)
class PinnedFile:
    url: str
    sha256: str
    size: int


def open_url(url: str, timeout: float) -> IO[bytes]:
    if not url.startswith("https://"):
        raise DownloadError(f"Refusing a non-HTTPS download: {url}")
    return urllib.request.urlopen(url, timeout=timeout)  # noqa: S310


def _copy(
    response: IO[bytes],
    output: IO[bytes],
    pinned: PinnedFile,
    clock: Callable[[], float],
) -> str:
    deadline = clock() + DEADLINE_SECONDS
    digest = hashlib.sha256()
    received = 0
    while chunk := response.read(CHUNK_BYTES):
        received += len(chunk)
        if received > pinned.size:
            raise DownloadError(f"{pinned.url} is larger than its pinned {pinned.size} bytes")
        if clock() > deadline:
            raise DownloadError(f"{pinned.url} took longer than {DEADLINE_SECONDS:.0f} s")
        digest.update(chunk)
        output.write(chunk)
    return digest.hexdigest()


def download(
    pinned: PinnedFile,
    destination: Path,
    opener: Opener = open_url,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Fetches into a temporary sibling and renames only a file with the pinned SHA-256."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=destination.parent, prefix=".download-")
    try:
        with os.fdopen(descriptor, "wb") as output, opener(pinned.url, SOCKET_TIMEOUT) as response:
            digest = _copy(response, output, pinned, clock)
        if digest != pinned.sha256:
            raise DownloadError(f"{pinned.url} does not match its pinned SHA-256; it was deleted")
        os.replace(temporary, destination)
    except (OSError, HTTPException) as error:
        raise DownloadError(f"Could not download {pinned.url}: {error}") from error
    finally:
        Path(temporary).unlink(missing_ok=True)
