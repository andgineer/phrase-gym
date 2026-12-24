from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import coach_card, coach_references, fresh_request_id, sentence

TYPED = "definately"
CORRECTION = {"original": "definately", "corrected": "definitely"}


def send(client: TestClient, lesson_name: str, **changes: Any) -> dict[str, Any]:
    body = {
        "request_id": fresh_request_id(),
        "text": TYPED,
        "learning_language": "en",
        "destination": {"kind": "new", "name": lesson_name},
    } | changes
    response = client.post("/api/coach/requests", json=body)
    assert response.status_code == 200, response.text
    return body | {"lesson_id": response.json()["lesson_id"]}


def replay(client: TestClient, sent: dict[str, Any], **changes: Any):
    body = {key: value for key, value in sent.items() if key != "lesson_id"}
    return client.post("/api/coach/requests", json=body | {"replay": True} | changes)


def card(request_id: str, corrected: bool = False) -> dict[str, Any]:
    spoken = sentence("I definitely agree with you.", "definitely")
    body: dict[str, Any] = {
        "result_id": request_id,
        "phrase": coach_card(request_id, target="definitely", sentences=[spoken]),
        "references": coach_references("s1"),
    }
    return body | ({"correction": CORRECTION} if corrected else {})


def deliver(client: TestClient, request_id: str, corrected: bool = False):
    return client.post(f"/api/imports/{request_id}/result", json=card(request_id, corrected))


def reject(client: TestClient, request_id: str):
    return client.post(
        f"/api/imports/{request_id}/failure",
        json={"error": "Not English", "retry_helps": False},
    )


def library_state(client: TestClient) -> tuple[object, ...]:
    with client.app.state.database.read() as connection:
        imports = [tuple(row) for row in connection.execute("SELECT * FROM imports")]
        cards = [tuple(row) for row in connection.execute("SELECT * FROM phrases ORDER BY id")]
        lessons = [row[0] for row in connection.execute("SELECT id FROM lessons ORDER BY id")]
    return imports, cards, lessons, client.get("/api/coach/inbox").json()


def published(client: TestClient, sent: dict[str, Any]) -> None:
    deliver(client, sent["request_id"]).raise_for_status()


def corrected(client: TestClient, sent: dict[str, Any]) -> None:
    deliver(client, sent["request_id"], corrected=True).raise_for_status()


def rejected(client: TestClient, sent: dict[str, Any]) -> None:
    reject(client, sent["request_id"]).raise_for_status()


def matched(client: TestClient, sent: dict[str, Any]) -> None:
    earlier = send(client, "Earlier")
    published(client, earlier)
    assert deliver(client, sent["request_id"]).json()["added_count"] == 0


COMPLETIONS = {
    "published": published,
    "corrected": corrected,
    "rejected": rejected,
    "matched in another lesson": matched,
}


def test_replaying_a_forgotten_send_queues_nothing(client: TestClient) -> None:
    unknown = {
        "request_id": fresh_request_id(),
        "text": TYPED,
        "learning_language": "en",
        "destination": {"kind": "new", "name": "Never made"},
    }
    before = library_state(client)
    answer = replay(client, unknown)
    assert answer.status_code == 410
    assert "Press Send" in answer.json()["detail"]
    assert library_state(client) == before


def test_replaying_waiting_work_acknowledges_it_without_a_second_request(
    client: TestClient,
) -> None:
    sent = send(client, "Waiting")
    answer = replay(client, sent)
    assert answer.json() == {"request_id": sent["request_id"], "lesson_id": sent["lesson_id"]}
    lessons = client.get("/api/lessons/destinations?language=en").json()
    assert [lesson["title"] for lesson in lessons].count("Waiting") == 1
    assert client.get("/api/coach/inbox").json()["pending"] == 1


@pytest.mark.parametrize("completion", COMPLETIONS)
def test_a_finished_send_replays_with_its_original_new_lesson(
    client: TestClient, completion: str
) -> None:
    sent = send(client, "Created by this send")
    COMPLETIONS[completion](client, sent)
    before = library_state(client)
    answer = replay(client, sent)
    assert answer.status_code == 200, answer.text
    assert answer.json() == {"request_id": sent["request_id"], "lesson_id": sent["lesson_id"]}
    assert library_state(client) == before


CHANGES = {
    "text": {"text": "definitely"},
    "language": {"learning_language": "de"},
    "destination": {"destination": {"kind": "new", "name": "Somewhere else"}},
    "replaced request": {"replaces": fresh_request_id()},
}


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("completion", [None, *COMPLETIONS])
def test_other_material_under_a_used_id_changes_nothing(
    client: TestClient, completion: str | None, change: str
) -> None:
    sent = send(client, "Created by this send")
    if completion:
        COMPLETIONS[completion](client, sent)
    before = library_state(client)
    for marked in (False, True):
        answer = replay(client, sent, replay=marked, **CHANGES[change])
        assert answer.status_code == 409, answer.text
    assert library_state(client) == before


@pytest.mark.parametrize("evidence", ["card deleted", "rejection dismissed"])
def test_a_replay_after_its_evidence_is_gone_cannot_revive_the_send(
    client: TestClient, evidence: str
) -> None:
    sent = send(client, "Created by this send")
    request_id = sent["request_id"]
    if evidence == "card deleted":
        published(client, sent)
        [phrase] = client.get("/api/phrases?language=en").json()["items"]
        client.delete(f"/api/phrases/{phrase['id']}").raise_for_status()
    else:
        rejected(client, sent)
        client.post(f"/api/coach/requests/{request_id}/dismiss").raise_for_status()
    before = library_state(client)
    assert replay(client, sent).status_code == 410
    assert deliver(client, request_id).status_code == 404
    assert reject(client, request_id).status_code == 404
    assert library_state(client) == before
