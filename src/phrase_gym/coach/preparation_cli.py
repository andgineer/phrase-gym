from pathlib import Path
from typing import Any, Protocol


class PreparationError(RuntimeError):
    def __init__(self, reason: str, attempt: Path | None = None, *, retry_helps: bool = True):
        super().__init__(reason)
        self.attempt = attempt
        self.retry_helps = retry_helps


class Cli(Protocol):
    async def ask(
        self,
        attempt: Path,
        step: str,
        prompt: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]: ...
