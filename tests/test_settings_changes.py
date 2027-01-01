"""Saving settings: a save carries only the changed choices."""

from typing import Any

import pytest
from fastapi.testclient import TestClient


def stored(client: TestClient) -> dict[str, Any]:
    return client.get("/api/settings").json()


def test_changes_from_two_old_copies_both_survive(client: TestClient) -> None:
    before = stored(client)
    assert (before["translation"]["en"], before["translation"]["de"]) == (False, True)
    for changes in (
        {"daily_due_limit": 10},
        {"return_pace": "often"},
        {"translation": {"en": True}},
        {"translation": {"de": False}},
    ):
        response = client.patch("/api/settings", json=changes)
        assert response.status_code == 200, response.text
        assert response.json() == stored(client)
    assert stored(client) == before | {
        "daily_due_limit": 10,
        "return_pace": "often",
        "translation": before["translation"] | {"en": True, "de": False},
    }


def test_a_change_that_leaves_both_daily_limits_at_zero_is_refused(client: TestClient) -> None:
    assert client.patch("/api/settings", json={"daily_due_limit": 0}).status_code == 200
    before = stored(client)
    refused = client.patch("/api/settings", json={"daily_new_limit": 0, "return_pace": "often"})
    assert refused.status_code == 422
    assert refused.json() == {
        "detail": "Value error, daily due and new limits cannot both be zero",
    }
    assert stored(client) == before


def test_only_an_explicit_null_clears_the_weekly_target(client: TestClient) -> None:
    client.patch("/api/settings", json={"weekly_target": 3, "weekly_target_paused": True})
    client.patch("/api/settings", json={"daily_new_limit": 2})
    assert (stored(client)["weekly_target"], stored(client)["weekly_target_paused"]) == (3, True)
    cleared = client.patch("/api/settings", json={"weekly_target": None}).json()
    assert (cleared["weekly_target"], cleared["weekly_target_paused"]) == (None, False)


@pytest.mark.parametrize(
    "changes",
    [{"daily_due_limit": None}, {"unknown": 1}, {"learning_timezone": "Mars/Olympus"}],
)
def test_an_invalid_change_is_refused(client: TestClient, changes: dict[str, Any]) -> None:
    before = stored(client)
    assert client.patch("/api/settings", json=changes).status_code == 422
    assert stored(client) == before
