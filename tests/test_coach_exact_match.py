import base64
import io
import sqlite3
import threading
import wave
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from phrase_gym.contracts.coach_contracts import CoachResult
from phrase_gym.server.coach_publication import CoachPublication
from tests.phrase_packages import (
    coach_card,
    coach_payload,
    lesson,
    make_package,
    phrase,
    publish,
    sentence,
    silent_reference,
    upload_take,
)
from tests.practice_client import Practice

TYPED = "strongly believe"


def send(client: TestClient, text: str = TYPED, lesson_name: str = "Coach practice") -> str:
    destination = {"kind": "new", "name": lesson_name}
    for choice in client.get("/api/lessons/destinations?language=en").json():
        if choice["title"] == lesson_name:
            destination = {"kind": "existing", "lesson_id": choice["id"]}
    payload = coach_payload(text) | {"destination": destination}
    response = client.post("/api/coach/requests", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["request_id"]


def other_reference() -> str:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16_000)
        audio.writeframes(b"\0\0" * 8_000)
    assert base64.b64encode(buffer.getvalue()).decode() != silent_reference()
    return base64.b64encode(buffer.getvalue()).decode()


def result(request_id: str, reference: str | None = None, **changes: object) -> dict[str, Any]:
    card = coach_card(request_id, **changes)
    audio = reference or silent_reference()
    return {
        "result_id": request_id,
        "phrase": card,
        "references": {entry["sentence_id"]: audio for entry in card["sentences"]},
    }


def changed_sentence(position: int, **changes: object) -> dict[str, object]:
    sentences = coach_card("card")["sentences"]
    sentences[position] |= changes
    return {"sentences": sentences}


def finish(client: TestClient, request_id: str, **changes: object) -> dict[str, Any]:
    response = client.post(f"/api/imports/{request_id}/result", json=result(request_id, **changes))
    assert response.status_code == 200, response.text
    return response.json()


def phrases(client: TestClient) -> list[dict[str, Any]]:
    return client.get("/api/phrases", params={"language": "en", "limit": 100}).json()["items"]


def references(client: TestClient) -> list[Path]:
    folder = client.app.state.database.data_dir / "references"
    return sorted(folder.iterdir()) if folder.exists() else []


def inbox(client: TestClient) -> list[dict[str, Any]]:
    return client.get("/api/coach/inbox").json()["items"]


def stored_requests(client: TestClient) -> list[str]:
    with client.app.state.database.read() as connection:
        return [row[0] for row in connection.execute("SELECT package_id FROM imports")]


def test_an_identical_card_sent_twice_while_waiting_is_kept_once(client: TestClient) -> None:
    first, second = send(client), send(client)
    assert finish(client, first)["added_count"] == 1
    assert finish(client, second) == {
        "package_id": second,
        "status": "added",
        "error": None,
        "added_count": 0,
    }
    [card] = phrases(client)
    assert len(references(client)) == 2
    assert inbox(client) == [
        {
            "request_id": second,
            "text": TYPED,
            "learning_language": "en",
            "outcome": "in_library",
            "reason": None,
            "needs_lesson": False,
            "correction": None,
        }
    ]
    assert stored_requests(client) == []
    # A repeated answer after a lost response is acknowledged; a different one is refused.
    url = f"/api/imports/{second}/result"
    assert client.post(url, json=result(second)).json()["added_count"] == 0
    changed = result(second, usage_contexts=["other"])
    assert client.post(url, json=changed).status_code == 409
    assert [item["id"] for item in phrases(client)] == [card["id"]]


def test_an_exact_match_leaves_the_learned_card_untouched(client: TestClient) -> None:
    finish(client, send(client))
    practice = Practice(client)
    card = practice.card()
    practice.rate(card, "not_yet")
    upload_take(client, card, str(uuid4())).raise_for_status()
    before = practice.phrase(card["phrase_id"])
    takes = practice.rows("SELECT id, path FROM recordings")
    reference = references(client)

    later = send(client, lesson_name="Another lesson")
    response = client.post(
        f"/api/imports/{later}/result", json=result(later, reference=other_reference())
    )
    assert response.json()["added_count"] == 0
    assert practice.phrase(card["phrase_id"]) == before
    assert practice.rows("SELECT id, path FROM recordings") == takes
    assert references(client) == reference
    [kept] = phrases(client)
    assert kept["lesson_title"] == "Coach practice"
    lessons = client.get("/api/lessons?language=en").json()["items"]
    assert {item["title"]: item["phrase_count"] for item in lessons} == {
        "Coach practice": 1,
        "Another lesson": 0,
    }
    assert [item["outcome"] for item in inbox(client)] == ["in_library"]


@pytest.mark.parametrize(
    "change",
    [
        {"sentences": coach_card("card")["sentences"][:1]},
        {"sentences": coach_card("card")["sentences"][::-1]},
        {"target": "Strongly believe"},
        {"explanation": "Target chunk: strongly believe. Say you are certain."},
        {"detailed_explanation": "Подробнее о выражении."},
        {"usage_contexts": ["Opinions"]},
        changed_sentence(0, text="we strongly believe this will help."),
        changed_sentence(0, hints=["strongly / be...", "strong / bel..."]),
        changed_sentence(0, hidden=[{"text": "believe"}]),
        changed_sentence(1, meaning="am certain"),
        changed_sentence(1, partner_line="Are you sure?"),
        changed_sentence(1, situation="In a meeting"),
    ],
)
def test_a_card_that_differs_in_one_detail_is_kept_beside_the_first(
    client: TestClient, change: dict[str, object]
) -> None:
    finish(client, send(client))
    later = send(client)
    assert finish(client, later, **change)["added_count"] == 1
    assert len(phrases(client)) == 2
    assert inbox(client) == []

    practice = Practice(client)
    first = practice.card()
    practice.rate(first, "got_it")
    upload_take(client, first, str(uuid4())).raise_for_status()
    second = practice.card()
    assert second["phrase_id"] != first["phrase_id"]
    assert practice.phrase(second["phrase_id"])["studied_at"] is None
    counts = practice.rows("SELECT phrase_id, COUNT(*) AS takes FROM recordings GROUP BY 1")
    assert counts == [{"phrase_id": first["phrase_id"], "takes": 1}]


def test_a_basic_card_differs_from_a_phrase_card_with_the_same_wording(client: TestClient) -> None:
    line = sentence("We strongly believe.", "strongly believe", meaning="truly think")
    finish(client, send(client, "we strongly believe"), sentences=[line])
    request_id = send(client, "we strongly believe")
    basic = {
        "target": "strongly believe",
        "text": "We strongly believe.",
        "hidden": [{"text": "strongly believe"}],
        "instruction": "Произнесите пропущенное.",
    }
    response = client.post(
        f"/api/imports/{request_id}/result",
        json={"result_id": request_id, "basic": basic, "references": {"s1": silent_reference()}},
    )
    assert response.json()["added_count"] == 1
    assert len(phrases(client)) == 2


def test_an_external_card_with_the_same_study_content_counts_as_a_match(
    client: TestClient,
) -> None:
    item = phrase(1)
    publish(client, make_package("first", [lesson("unit-1", "Meetings", [item])]))
    publish(client, make_package("second", [lesson("unit-1", "Meetings", [item])], "again"))
    assert len(phrases(client)) == 2
    request_id = send(client, "Complete phrase number 1.")
    same = {key: value for key, value in item.items() if key != "item_id"}
    assert finish(client, request_id, **same)["added_count"] == 0
    # Existing cards are never merged or removed, even when they repeat each other.
    assert [card["text"] for card in phrases(client)] == ["Complete phrase number 1."] * 2
    [notice] = inbox(client)
    assert notice["outcome"] == "in_library"


def test_concurrent_identical_cards_publish_once_without_orphaned_audio(
    client: TestClient,
) -> None:
    requests = [send(client) for _ in range(4)]
    publication = CoachPublication(client.app.state.database)
    start = threading.Barrier(len(requests))
    outcomes: list[object] = []

    def publish_one(request_id: str) -> None:
        start.wait()
        outcomes.append(publication.publish(request_id, CoachResult(**result(request_id))))

    threads = [threading.Thread(target=publish_one, args=(item,)) for item in requests]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcome["added_count"] for outcome in outcomes) == [0, 0, 0, 1]  # type: ignore[index]
    assert len(phrases(client)) == 1
    assert len(references(client)) == 2
    assert [item["outcome"] for item in inbox(client)] == ["in_library"] * 3
    assert stored_requests(client) == []


def test_removing_the_matched_card_clears_its_notice(client: TestClient) -> None:
    finish(client, send(client))
    finish(client, send(client))
    [card] = phrases(client)
    assert len(inbox(client)) == 1
    client.delete(f"/api/phrases/{card['id']}").raise_for_status()
    assert inbox(client) == []


def test_deleting_a_lesson_clears_the_notices_of_its_cards(client: TestClient) -> None:
    card = {
        "target": "definitely",
        "sentences": [sentence("I definitely agree.", "definitely", meaning="without doubt")],
    }
    finish(client, send(client, "definately"), **card)
    request_id = send(client, "definately")
    correction = {"original": "definately", "corrected": "definitely"}
    client.post(
        f"/api/imports/{request_id}/result",
        json=result(request_id, **card) | {"correction": correction},
    ).raise_for_status()
    assert [item["outcome"] for item in inbox(client)] == ["in_library"]
    [coach] = client.get("/api/lessons/destinations?language=en").json()
    preview = client.request("DELETE", f"/api/lessons/{coach['id']}", json={}).json()
    client.request(
        "DELETE", f"/api/lessons/{coach['id']}", json={"confirmation": preview["confirmation"]}
    ).raise_for_status()
    assert inbox(client) == []


@pytest.mark.parametrize("matching", [False, True])
def test_a_failed_publication_rolls_back_and_keeps_the_request(
    client: TestClient, matching: bool
) -> None:
    if matching:
        finish(client, send(client))
    before = references(client)
    request_id = send(client)
    database = client.app.state.database
    table = "coach_notices" if matching else "phrases"
    with database.write() as connection:
        connection.execute(
            f"CREATE TRIGGER stop BEFORE INSERT ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'publication failed'); END",
        )
    with pytest.raises(sqlite3.IntegrityError, match="publication failed"):
        client.post(f"/api/imports/{request_id}/result", json=result(request_id))
    assert references(client) == before
    assert len(phrases(client)) == int(matching)
    assert inbox(client) == []
    assert client.get(f"/api/imports/{request_id}").json()["status"] == "pending"
    with database.write() as connection:
        connection.execute("DROP TRIGGER stop")
    assert finish(client, request_id)["added_count"] == int(not matching)
    assert stored_requests(client) == []
