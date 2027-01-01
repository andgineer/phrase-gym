from typing import Any

from fastapi.testclient import TestClient

from tests.phrase_packages import coach_card, coach_payload, coach_references

TYPED = "strongly believe"


def send(client: TestClient, destination: dict[str, str]) -> dict[str, Any]:
    response = client.post(
        "/api/coach/requests", json=coach_payload(TYPED) | {"destination": destination}
    )
    assert response.status_code == 200, response.text
    return response.json()


def claim(client: TestClient, request_id: str) -> dict[str, Any]:
    work = client.post("/api/imports/coach/next").json()
    assert work["package_id"] == request_id
    return work


def finish(client: TestClient, request_id: str, **changes: object) -> None:
    client.post(
        f"/api/imports/{request_id}/result",
        json={
            "result_id": request_id,
            "phrase": coach_card(request_id, **changes),
            "references": coach_references(),
        },
    ).raise_for_status()


def change_settings(client: TestClient, **changes: object) -> None:
    settings = client.get("/api/settings").json()
    client.patch("/api/settings", json=settings | changes).raise_for_status()


def only_card(client: TestClient) -> dict[str, Any]:
    [card] = client.get("/api/phrases", params={"language": "en"}).json()["items"]
    return card


def test_a_resend_after_deleting_the_card_uses_the_current_help_choice(client: TestClient) -> None:
    first = send(client, {"kind": "new", "name": "Coach practice"})
    assert claim(client, first["request_id"])["translation"] is False
    finish(client, first["request_id"])
    change_settings(client, translation={"en": True})
    client.delete(f"/api/phrases/{only_card(client)['id']}").raise_for_status()

    again = send(client, {"kind": "existing", "lesson_id": first["lesson_id"]})
    work = claim(client, again["request_id"])
    assert (work["translation"], work["native_language"]) == (True, "ru")
    finish(client, again["request_id"], explanation="Цель: strongly believe.")
    assert only_card(client)["lesson_title"] == "Coach practice"


def test_a_resend_uses_the_current_native_language_and_its_own_lesson(client: TestClient) -> None:
    first = send(client, {"kind": "new", "name": "First lesson"})
    claim(client, first["request_id"])
    finish(client, first["request_id"])
    change_settings(client, native_language="en")
    # The first card stays; the second send is prepared for its own lesson and choices.
    again = send(client, {"kind": "new", "name": "Second lesson"})
    work = claim(client, again["request_id"])
    assert (work["native_language"], work["translation"]) == ("en", False)
    finish(client, again["request_id"], explanation="Target: strongly believe, said firmly.")
    lessons = client.get("/api/phrases", params={"language": "en"}).json()["items"]
    assert sorted(card["lesson_title"] for card in lessons) == ["First lesson", "Second lesson"]


def test_a_resend_after_deleting_its_lesson_goes_to_the_new_choice(client: TestClient) -> None:
    first = send(client, {"kind": "new", "name": "Doomed lesson"})
    claim(client, first["request_id"])
    finish(client, first["request_id"])
    lesson_id = first["lesson_id"]
    preview = client.request("DELETE", f"/api/lessons/{lesson_id}", json={}).json()
    client.request(
        "DELETE", f"/api/lessons/{lesson_id}", json={"confirmation": preview["confirmation"]}
    ).raise_for_status()
    change_settings(client, translation={"en": True})

    again = send(client, {"kind": "new", "name": "Fresh lesson"})
    assert claim(client, again["request_id"])["translation"] is True
    finish(client, again["request_id"])
    assert only_card(client)["lesson_title"] == "Fresh lesson"
    assert client.get("/api/coach/inbox").json() == {"items": [], "pending": 0}


def test_a_waiting_request_keeps_the_choices_captured_when_it_was_sent(
    client: TestClient,
) -> None:
    waiting = send(client, {"kind": "new", "name": "Coach practice"})
    change_settings(client, translation={"en": True}, native_language="en")
    later = send(client, {"kind": "existing", "lesson_id": waiting["lesson_id"]})
    first = claim(client, waiting["request_id"])
    assert (first["translation"], first["native_language"]) == (False, "ru")
    client.post(
        f"/api/imports/{waiting['request_id']}/failure", json={"error": "timed out"}
    ).raise_for_status()
    second = claim(client, later["request_id"])
    assert (second["translation"], second["native_language"]) == (True, "en")
    client.post(f"/api/coach/requests/{waiting['request_id']}/retry").raise_for_status()
    finish(client, later["request_id"])
    retried = claim(client, waiting["request_id"])
    assert (retried["translation"], retried["native_language"]) == (False, "ru")
