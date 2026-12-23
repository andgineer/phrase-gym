import base64
import subprocess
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

    def download(self, script: str, output: IO[bytes]) -> None:
        self._run(script, output)
