"""Discover the signed-in account's tier and entitled models without running a prompt.

Copied from news-recap's Antigravity discovery.
"""

import asyncio
import json
import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from phrase_gym.coach.agents.config import agent_env

logger = logging.getLogger(__name__)

DISCOVERY_TIMEOUT = 45
_SHUTDOWN_TIMEOUT = 5


@dataclass(frozen=True)
class AntigravityCatalog:
    """Live account metadata returned by ``agy acp`` on ``session/new``."""

    tier_id: str
    current_model_id: str
    model_ids: tuple[str, ...]


def discover_models(agy: str, timeout: float = DISCOVERY_TIMEOUT) -> AntigravityCatalog | None:
    """Get a fresh catalog using the existing login, never an API key."""
    try:
        return asyncio.run(_discover_models(agy, timeout))
    except (OSError, ValueError, TimeoutError, KeyError, TypeError) as error:
        logger.error("Cannot verify Antigravity free-tier models: %s", error)
        return None


async def _request(
    process: asyncio.subprocess.Process,
    request_id: int,
    method: str,
    params: dict[str, Any],
) -> Any:
    if process.stdin is None or process.stdout is None:
        raise ValueError("Antigravity discovery has no pipes")
    request = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
    process.stdin.write((json.dumps(request) + "\n").encode())
    await process.stdin.drain()
    while line := await process.stdout.readline():
        response = json.loads(line)
        if not isinstance(response, dict):
            raise TypeError("Invalid Antigravity discovery response")
        if response.get("id") == request_id and "method" not in response:
            if "error" in response:
                raise ValueError(f"Antigravity {method} failed")
            return response["result"]
        if "method" in response and "id" in response:
            # Discovery grants no filesystem, terminal or permission capabilities.
            reply = {
                "jsonrpc": "2.0",
                "id": response["id"],
                "error": {"code": -32601, "message": "Metadata discovery only"},
            }
            process.stdin.write((json.dumps(reply) + "\n").encode())
            await process.stdin.drain()
    raise ValueError("Antigravity closed discovery before returning account metadata")


async def _read_catalog(process: asyncio.subprocess.Process, cwd: str) -> AntigravityCatalog:
    await _request(process, 1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}})
    result = await _request(process, 2, "session/new", {"cwd": cwd, "mcpServers": []})
    # No session/prompt is sent: these calls consume no inference quota.
    model_ids = tuple(model["modelId"] for model in result["models"]["availableModels"])
    tier_id = result["_meta"]["antigravity"]["tier"]["id"]
    current = result["models"]["currentModelId"]
    if not all(isinstance(value, str) for value in (tier_id, current, *model_ids)):
        raise TypeError("Antigravity returned non-text model metadata")
    return AntigravityCatalog(tier_id, current, model_ids)


async def _discover_models(agy: str, timeout: float) -> AntigravityCatalog:
    with (
        tempfile.TemporaryDirectory(prefix="phrase-gym-agy-models-") as tmp,
        (Path(tmp) / "stderr.log").open("w", encoding="utf-8") as stderr,
    ):
        process = await asyncio.create_subprocess_exec(
            agy,
            "acp",
            "--log-file",
            str(Path(tmp) / "agy.log"),
            cwd=tmp,
            env=agent_env(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=stderr,
        )
        try:
            return await asyncio.wait_for(_read_catalog(process, tmp), timeout)
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), _SHUTDOWN_TIMEOUT)
                except TimeoutError:
                    process.kill()
                    await process.wait()
