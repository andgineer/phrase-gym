import sqlite3

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import (
    coach_card,
    coach_references,
    fresh_request_id,
    request_status,
    sentence,
)


def send(client: TestClient, text: str, destination: dict[str, str], language: str = "en"):
    return client.post(
        "/api/coach/requests",
        json={
            "request_id": fresh_request_id(),
            "text": text,
            "learning_language": language,
            "destination": destination,
        },
    )


def destinations(client: TestClient, language: str = "en"):
    return client.get("/api/lessons/destinations", params={"language": language}).json()


def new(name: str) -> dict[str, str]:
    return {"kind": "new", "name": name}


def existing(lesson_id: str) -> dict[str, str]:
    return {"kind": "existing", "lesson_id": lesson_id}


def prepared(client: TestClient, request_id: str, **card: object):
    return client.post(
        f"/api/imports/{request_id}/result",
        json={
            "result_id": request_id,
            "references": coach_references(),
            **(card or {"phrase": coach_card(request_id)}),
        },
    )


def test_submission_requires_an_available_lesson_or_nonblank_name(client: TestClient) -> None:
    assert send(client, "German", new("  ")).status_code == 422
    assert (
        client.post(
            "/api/coach/requests", json={"text": "t", "learning_language": "en"}
        ).status_code
        == 422
    )
    created = send(client, "Tisch", new("  Deutsch  "), "de").json()
    assert destinations(client) == []
    assert destinations(client, "de") == [
        {"id": created["lesson_id"], "title": "Deutsch", "source_label": ""},
    ]
    assert send(client, "German", existing(created["lesson_id"])).status_code == 404
    assert (
        client.get("/api/lessons", params={"language": "de"}).json()["items"][0]["phrase_count"]
        == 0
    )


def test_each_send_keeps_its_own_destination(client: TestClient) -> None:
    accepted = send(client, "Strongly believe", new("First")).json()
    later = send(client, "strongly believe", new("Second")).json()
    assert later["request_id"] != accepted["request_id"]
    assert [item["title"] for item in destinations(client)] == ["Second", "First"]
    prepared(client, accepted["request_id"]).raise_for_status()
    prepared(
        client,
        later["request_id"],
        phrase=coach_card(
            later["request_id"],
            sentences=[sentence("They strongly believe it.", "strongly believe")],
        ),
        references=coach_references("s1"),
    ).raise_for_status()
    titles = sorted(
        item["lesson_title"] for item in client.get("/api/phrases?language=en").json()["items"]
    )
    assert titles == ["First", "Second"]


def test_creation_and_enqueue_roll_back_together(client: TestClient) -> None:
    database = client.app.state.database
    with database.write() as connection:
        connection.execute(
            "CREATE TRIGGER stop_enqueue BEFORE INSERT ON imports "
            "BEGIN SELECT RAISE(ABORT, 'enqueue failed'); END",
        )
    with pytest.raises(sqlite3.IntegrityError, match="enqueue failed"):
        send(client, "strongly believe", new("Never created"))
    assert destinations(client) == []
    assert client.post("/api/imports/coach/next").json() is None


def test_publication_failure_rolls_back_cards_references_and_status(client: TestClient) -> None:
    accepted = send(client, "strongly believe", new("Retry after rollback")).json()
    database = client.app.state.database
    with database.write() as connection:
        connection.execute(
            "CREATE TRIGGER stop_publication AFTER INSERT ON phrases "
            "BEGIN SELECT RAISE(ABORT, 'publication failed'); END",
        )
    request_id = accepted["request_id"]
    with pytest.raises(sqlite3.IntegrityError, match="publication failed"):
        prepared(client, request_id)
    assert client.get("/api/phrases?language=en").json()["items"] == []
    assert list((database.data_dir / "references").iterdir()) == []
    assert request_status(client, request_id)["status"] == "pending"
    with database.write() as connection:
        connection.execute("DROP TRIGGER stop_publication")
    assert prepared(client, request_id).json()["added_count"] == 1
    assert len(list((database.data_dir / "references").iterdir())) == 2


@pytest.mark.parametrize("claim", [False, True])
def test_deleted_destination_requires_a_new_choice(client: TestClient, claim: bool) -> None:
    accepted = send(client, "Strongly believe", new("To delete")).json()
    request_id = accepted["request_id"]
    if claim:
        assert client.post("/api/imports/coach/next").json()["package_id"] == request_id
    client.delete(f"/api/lessons/{accepted['lesson_id']}").raise_for_status()
    if claim:
        assert prepared(client, request_id).json()["status"] == "error"
    else:
        assert client.post("/api/imports/coach/next").json() is None
    assert client.get("/api/phrases?language=en").json()["items"] == []
    [item] = client.get("/api/coach/inbox").json()["items"]
    assert item["outcome"] == "failed"
    assert item["needs_lesson"] is True
    assert "Выбранный урок удалён" in item["reason"]
    assert client.post(f"/api/coach/requests/{request_id}/retry").status_code == 409

    replacement = client.post(
        "/api/coach/requests",
        json={
            "request_id": fresh_request_id(),
            "text": item["text"],
            "learning_language": "en",
            "destination": new("Replacement"),
            "replaces": request_id,
        },
    ).json()
    assert replacement["request_id"] != request_id
    assert replacement["lesson_id"] != accepted["lesson_id"]
    assert client.get("/api/coach/inbox").json()["items"] == []
    assert prepared(client, request_id).status_code == 404
    assert prepared(client, replacement["request_id"]).json()["status"] == "added"
    [found] = client.get("/api/phrases?language=en").json()["items"]
    assert found["lesson_title"] == "Replacement"
