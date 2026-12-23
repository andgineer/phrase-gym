import base64
import subprocess
from collections.abc import Callable
from typing import IO

from phrase_gym.deploy.service import ServiceError


class RemoteHost:
    def __init__(self, destination: str):
        self.destination = destination

    def _command(self, script: str) -> list[str]:
        # Encoding spares the script a second round of quoting by the remote login shell.
        encoded = base64.b64encode(f"set -euo pipefail\n{script}".encode()).decode()
        return ["ssh", self.destination, f"echo {encoded} | base64 -d | bash"]

    def _run(self, script: str, stdout: int | IO[bytes] | None) -> bytes:
        try:
            result = subprocess.run(  # noqa: S603
                self._command(script),
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                check=False,
            )
        except OSError as error:
            raise ServiceError(f"ssh is not available: {error}") from error
        if result.returncode:
            raise ServiceError(f"{self.destination}: exit code {result.returncode}; see above.")
        return result.stdout or b""

    def run(self, script: str) -> None:
        self._run(script, None)

    def capture(self, script: str) -> str:
        return self._run(script, subprocess.PIPE).decode()

    def upload(self, script: str, write: Callable[[IO[bytes]], None]) -> None:
        encoded = base64.b64encode(f"set -euo pipefail\n{script}".encode()).decode()
        # The script travels as an argument here, because the upload itself occupies stdin.
        command = ["ssh", self.destination, f'bash -c "$(echo {encoded} | base64 -d)"']
        try:
            with subprocess.Popen(command, stdin=subprocess.PIPE) as process:  # noqa: S603
                if process.stdin:
                    write(process.stdin)
            failed = process.returncode != 0
        except BrokenPipeError:
            failed = True
        except FileNotFoundError as error:
            raise ServiceError(f"The upload could not start or read a file: {error}") from error
        if failed:
            raise ServiceError(f"{self.destination}: the upload failed; see above.")

    def download(self, script: str, output: IO[bytes]) -> None:
        self._run(script, output)
