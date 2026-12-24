import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from tests.phrase_packages import (
    coach_card,
    coach_payload,
    coach_references,
    fresh_request_id,
    prepare_typed,
    publish,
    sentence,
    submit_coach,
)
from tests.practice_client import Practice

TYPED = "strongly believe — We strongly believe this will help."


def submit(client: TestClient, text: str = TYPED) -> dict[str, str]:
    response = submit_coach(client, text)
    assert response.status_code == 200, response.text
    return response.json()


def result(package_id: str, **changes: object) -> dict[str, object]:
    return {
        "result_id": package_id,
        "phrase": coach_card(package_id, **changes),
        "references": coach_references(),
    }


def coach_lesson(client: TestClient) -> dict[str, object]:
    [item] = [
        lesson
        for lesson in client.get("/api/lessons?language=en").json()["items"]
        if lesson["title"] == "Coach practice"
    ]
    return item


def stored_requests(client: TestClient) -> list[str]:
    with client.app.state.database.read() as connection:
        return [row[0] for row in connection.execute("SELECT package_id FROM imports")]


def test_typed_text_waits_offline_and_survives_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(tmp_path))
    with TestClient(create_app()) as client:
        payload = coach_payload(f"  {TYPED}  ")
        saved = client.post("/api/coach/requests", json=payload).json()
        assert saved == {"request_id": payload["request_id"], "lesson_id": saved["lesson_id"]}
        assert client.get(f"/api/imports/{saved['request_id']}").json()["status"] == "pending"
        assert client.post("/api/imports/coach/next").json()["text"] == TYPED
    with TestClient(create_app()) as client:
        work = client.post("/api/imports/coach/next").json()
        assert work == {
            "package_id": saved["request_id"],
            "text": TYPED,
            "learning_language": "en",
            "native_language": "ru",
            "translation": False,
            "provider": "autodetect",
            "speech_backend": "auto",
        }
        url = f"/api/imports/{work['package_id']}/result"
        first = client.post(url, json=result(saved["request_id"]))
        assert first.json() == {
            "package_id": saved["request_id"],
            "status": "added",
            "error": None,
            "added_count": 1,
        }
        # The finished request is gone at once; a lost response is answered from the live card.
        assert stored_requests(client) == []
        assert client.post(url, json=result(saved["request_id"])).json() == first.json()
        changed = result(saved["request_id"], explanation="Another explanation of the chunk.")
        assert client.post(url, json=changed).status_code == 409
        assert client.post("/api/imports/coach/next").json() is None
        assert coach_lesson(client)["phrase_count"] == 1
        assert client.get("/api/coach/inbox").json() == {"items": [], "pending": 0}


def test_every_send_of_the_same_text_is_prepared(client: TestClient) -> None:
    first = submit(client)["request_id"]
    second = submit(client, TYPED.upper().replace(" ", "  "))["request_id"]
    assert first != second
    assert client.post("/api/imports/coach/next").json()["package_id"] == first
    third = submit(client)["request_id"]
    client.post(f"/api/imports/{first}/result", json=result(first)).raise_for_status()
    fourth = submit(client)["request_id"]
    assert sorted(stored_requests(client)) == sorted([second, third, fourth])
    assert client.get("/api/coach/inbox").json()["pending"] == 3


def test_a_send_repeated_after_a_lost_response_is_saved_once(client: TestClient) -> None:
    payload = coach_payload(TYPED)
    first = client.post("/api/coach/requests", json=payload).json()
    again = client.post("/api/coach/requests", json=payload).json()
    assert again == first
    assert [
        lesson["title"] for lesson in client.get("/api/lessons/destinations?language=en").json()
    ] == ["Coach practice"]
    assert stored_requests(client) == [payload["request_id"]]
    other = payload | {"text": "keep going"}
    assert client.post("/api/coach/requests", json=other).status_code == 409

    request_id = str(payload["request_id"])
    client.post("/api/imports/coach/next")
    client.post(f"/api/imports/{request_id}/result", json=result(request_id)).raise_for_status()
    finished = client.post("/api/coach/requests", json=payload).json()
    assert finished == first
    assert stored_requests(client) == []
    assert coach_lesson(client)["phrase_count"] == 1


def test_a_request_id_must_be_a_fresh_coach_identifier(client: TestClient) -> None:
    for request_id in (
        None,
        "",
        "strongly-believe",
        "coach-" + "a" * 32,
        fresh_request_id().upper(),
    ):
        payload = coach_payload(TYPED) | {"request_id": request_id}
        assert client.post("/api/coach/requests", json=payload).status_code == 422


def test_an_external_package_identity_cannot_become_a_coach_request(
    client: TestClient, package: dict[str, object]
) -> None:
    publish(client, package)
    with client.app.state.database.write() as connection:
        request_id = fresh_request_id()
        connection.execute("UPDATE imports SET package_id=?", (request_id,))
    payload = coach_payload(TYPED) | {"request_id": request_id}
    assert client.post("/api/coach/requests", json=payload).status_code == 409
    assert client.get(f"/api/imports/{request_id}").json()["status"] == "added"


def test_typed_phrase_and_word_share_one_coach_lesson_apart_from_courses(
    client: TestClient, package: dict[str, object]
) -> None:
    publish(client, package)
    prepare_typed(client, TYPED)
    word_contexts = [
        sentence("She was reluctant to leave.", "reluctant", meaning="unwilling"),
        sentence(
            "He seemed reluctant to talk.", "reluctant", sentence_id="s2", meaning="not eager"
        ),
        sentence("I'm reluctant to change it.", "reluctant", sentence_id="s3", meaning="hesitant"),
    ]
    prepare_typed(
        client,
        "reluctant",
        target="reluctant",
        explanation="Word: reluctant — unwilling and slow to do something.",
        sentences=word_contexts,
    )
    titles = [lesson["title"] for lesson in client.get("/api/lessons?language=en").json()["items"]]
    assert titles == ["Meetings", "Coach practice"]
    assert coach_lesson(client)["phrase_count"] == 2
    found = client.get("/api/phrases", params={"language": "en", "query": "reluctant"}).json()[
        "items"
    ]
    details = client.get(f"/api/phrases/{found[0]['id']}").json()
    assert details["source_label"] is None
    practice = Practice(client)
    card = practice.card()
    assert card["prompt"]["meaning"]


def test_invalid_results_never_become_phrases(client: TestClient) -> None:
    package_id = submit(client)["request_id"]
    client.post("/api/imports/coach/next")
    url = f"/api/imports/{package_id}/result"
    wrong_item = result(package_id)
    wrong_item["phrase"]["item_id"] = "other-item"  # type: ignore[index]
    assert client.post(url, json=wrong_item).status_code == 409
    bad_audio = result(package_id)
    bad_audio["references"]["s1"] = base64.b64encode(b"not wave").decode()
    response = client.post(url, json=bad_audio)
    assert response.status_code == 409
    assert "invalid reference audio" in response.text
    no_hints = result(package_id)
    no_hints["phrase"]["sentences"][0]["hints"] = []  # type: ignore[index]
    assert client.post(url, json=no_hints).status_code == 422
    unknown = result(package_id, target_chunk="strongly believe")
    assert client.post(url, json=unknown).status_code == 422
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 0
    assert client.get(f"/api/imports/{package_id}").json()["status"] == "preparing"


def test_blank_or_oversized_text_is_rejected(client: TestClient) -> None:
    assert submit_coach(client, "   ").status_code == 422
    assert submit_coach(client, "x" * 1001).status_code == 422
    assert client.post("/api/imports/coach/next").json() is None


def test_coach_routes_ignore_external_packages(
    client: TestClient, package: dict[str, object]
) -> None:
    publish(client, package)
    package_id = package["package_id"]
    assert client.post(f"/api/imports/{package_id}/failure", json={"error": "x"}).status_code == 404
    assert (
        client.post(f"/api/imports/{package_id}/result", json=result(str(package_id))).status_code
        == 404
    )
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 404
    assert client.get(f"/api/imports/{package_id}").json()["status"] == "added"


def test_a_short_accurate_translation_is_a_complete_explanation(client: TestClient) -> None:
    status = prepare_typed(client, "poison — We strongly believe this will help.", explanation="яд")
    assert status["status"] == "added"
    lesson = coach_lesson(client)["id"]
    [phrase] = client.get("/api/phrases", params={"language": "en", "lesson_id": lesson}).json()[
        "items"
    ]
    assert client.get(f"/api/phrases/{phrase['id']}").json()["explanation"] == "яд"
