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
    return {
        "result_id": request_id,
        "phrase": coach_card(request_id, **changes),
        "reference": reference or silent_reference(),
    }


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
    assert len(references(client)) == 1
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
        {"cues": [{"situation": "We __________ that the plan will work. (=We truly think)"}]},
        {"explanation": "Target chunk: strongly believe. Say you are certain."},
        {"detailed_explanation": "Подробнее о выражении."},
        {"recall_hints": ["strongly / be...", "strong / bel..."]},
        {"usage_contexts": ["Opinions"]},
        {"text": "we strongly believe this will help."},
        {
            "cues": [
                {
                    "situation": "We __________ that the plan will work. (=We truly think)",
                    "partner_line": "Are you sure?",
                },
                {"situation": "I __________ she is right about this. (=I am sure)"},
            ]
        },
    ],
)
def test_a_card_that_differs_in_one_detail_is_kept_beside_the_first(
    client: TestClient, change: dict[str, object]
) -> None:
    finish(client, send(client))
    later = send(client)
    assert finish(client, later, **change)["added_count"] == 1
    assert len(phrases(client)) == 2
    assert len(references(client)) == 2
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
    finish(client, send(client, "we strongly believe"), text="We strongly believe.")
    request_id = send(client, "we strongly believe")
    basic = {
        "target": "strongly believe",
        "text": "We strongly believe.",
        "cue": "We __________.",
        "instruction": "Произнесите пропущенное.",
    }
    response = client.post(
        f"/api/imports/{request_id}/result",
        json={"result_id": request_id, "basic": basic, "reference": silent_reference()},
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
    assert len(references(client)) == 1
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
    finish(client, send(client, "definately"), text="I definitely agree.")
    request_id = send(client, "definately")
    correction = {"original": "definately", "corrected": "definitely"}
    client.post(
        f"/api/imports/{request_id}/result",
        json=result(request_id, text="I definitely agree.")
        | {"correction": correction, "target": "definitely"},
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
