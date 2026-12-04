import asyncio
import time
from pathlib import Path

import httpx
import pytest

from phrase_gym.server.app import create_app
from tests.phrase_packages import coach_payload


def scenario(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, steps) -> None:
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(tmp_path))
    app = create_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            await steps(client)

    asyncio.run(run())


def test_a_waiting_claim_receives_text_submitted_while_it_waits(tmp_path, monkeypatch) -> None:
    async def steps(client: httpx.AsyncClient) -> None:
        started = time.monotonic()
        claim = asyncio.create_task(client.post("/api/imports/coach/next?wait=20"))
        await asyncio.sleep(0.2)
        assert not claim.done()
        submitted = await client.post("/api/coach/requests", json=coach_payload("by and large"))
        work = (await asyncio.wait_for(claim, 5)).json()
        assert work["package_id"] == submitted.json()["request_id"]
        assert time.monotonic() - started < 5

    scenario(tmp_path, monkeypatch, steps)


def test_a_retried_failure_wakes_a_waiting_claim(tmp_path, monkeypatch) -> None:
    async def steps(client: httpx.AsyncClient) -> None:
        await client.post("/api/coach/requests", json=coach_payload("by and large"))
        work = (await client.post("/api/imports/coach/next")).json()
        failure = {"error": "service down", "retry_helps": True}
        await client.post(f"/api/imports/{work['package_id']}/failure", json=failure)
        claim = asyncio.create_task(client.post("/api/imports/coach/next?wait=20"))
        await asyncio.sleep(0.2)
        assert not claim.done()
        await client.post(f"/api/coach/requests/{work['package_id']}/retry")
        assert (await asyncio.wait_for(claim, 5)).json()["package_id"] == work["package_id"]

    scenario(tmp_path, monkeypatch, steps)


def test_an_idle_claim_returns_nothing_after_its_wait(tmp_path, monkeypatch) -> None:
    async def steps(client: httpx.AsyncClient) -> None:
        started = time.monotonic()
        assert (await client.post("/api/imports/coach/next?wait=0.3")).json() is None
        assert 0.3 <= time.monotonic() - started < 5
        too_long = await client.post("/api/imports/coach/next?wait=86401")
        assert too_long.status_code == 422

    scenario(tmp_path, monkeypatch, steps)
