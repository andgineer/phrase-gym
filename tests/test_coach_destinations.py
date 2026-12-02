import sqlite3

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from tests.phrase_packages import (
    coach_card,
    lesson,
    make_package,
    phrase,
    publish,
    silent_reference,
)


def send(client: TestClient, text: str, destination: dict[str, str], language: str = "en"):
    return client.post(
        "/api/coach/requests",
        json={"text": text, "learning_language": language, "destination": destination},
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
            "reference": silent_reference(),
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


def test_duplicate_does_not_create_lesson_or_change_saved_destination(client: TestClient) -> None:
    accepted = send(client, "Strongly believe", new("First")).json()
    later = send(client, "strongly believe", new("Ignored")).json()
    assert later == {**accepted, "outcome": "waiting"}
    assert [item["title"] for item in destinations(client)] == ["First"]
    send(client, "keep going", new("Second")).raise_for_status()
    assert [item["title"] for item in destinations(client)] == ["Second", "First"]
    prepared(client, accepted["request_id"]).raise_for_status()
    later = send(client, "strongly believe", new("Ignored")).json()
    assert later == {**accepted, "outcome": "in_library"}
    [found] = client.get("/api/phrases?language=en").json()["items"]
    assert found["lesson_title"] == "First"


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
            "CREATE TRIGGER stop_publication BEFORE UPDATE OF correction_json ON imports "
            "BEGIN SELECT RAISE(ABORT, 'publication failed'); END",
        )
    request_id = accepted["request_id"]
    with pytest.raises(sqlite3.IntegrityError, match="publication failed"):
        prepared(client, request_id)
    assert client.get("/api/phrases?language=en").json()["items"] == []
    assert list((database.data_dir / "references").iterdir()) == []
    assert client.get(f"/api/imports/{request_id}").json()["status"] == "pending"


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

    reclaimed = send(client, item["text"], new("Replacement")).json()
    assert reclaimed["request_id"] == request_id
    assert reclaimed["lesson_id"] != accepted["lesson_id"]
    assert client.get("/api/coach/inbox").json()["items"] == []
    assert prepared(client, request_id).json()["status"] == "added"
    [found] = client.get("/api/phrases?language=en").json()["items"]
    assert found["lesson_title"] == "Replacement"


@pytest.mark.parametrize("old_lesson_exists", [False, True])
def test_upgrade_keeps_old_destinations_and_external_identities(
    client: TestClient,
    old_lesson_exists: bool,
) -> None:
    publish(client, make_package("first", [lesson("unit-1", "Meetings", [phrase(1)])]))
    [external] = destinations(client)
    [old_phrase] = client.get("/api/phrases?language=en").json()["items"]
    client.delete(f"/api/phrases/{old_phrase['id']}").raise_for_status()
    database = client.app.state.database
    with database.write() as connection:
        connection.execute("DROP TABLE lesson_languages")
        connection.execute("ALTER TABLE imports DROP COLUMN destination_id")
        connection.execute("UPDATE meta SET value='13' WHERE key='schema_version'")
        if old_lesson_exists:
            connection.execute(
                "INSERT INTO lessons VALUES ('legacy-lesson', 'phrase-gym-coach', "
                "'added-with-coach', 'Added with Coach', 'Added with Coach', "
                "'added with coach', '2026-11-01T09:00:00+00:00', 0)",
            )
            connection.execute(
                "INSERT INTO imports (package_id, content_hash, payload, status, kind, created_at) "
                'VALUES (\'coach-deleted\', \'h\', \'{"text":"Tisch","learning_language":"de"}\', '
                "'added', 'coach', '2026-11-01T09:00:00+00:00')",
            )
        connection.execute(
            "INSERT INTO imports (package_id, content_hash, payload, status, kind, created_at) "
            "VALUES ('coach-old', 'h', '{\"text\":\"strongly believe\"}', "
            "'preparing', 'coach', '2026-11-01T10:00:00+00:00')",
        )
    with TestClient(create_app()) as upgraded:
        legacy = next(
            item for item in destinations(upgraded) if item["title"] == "Added with Coach"
        )
        assert external in destinations(upgraded)
        if old_lesson_exists:
            assert legacy["id"] == "legacy-lesson"
            assert destinations(upgraded, "de") == [legacy]
        else:
            assert destinations(upgraded, "de") == []
        assert upgraded.post("/api/imports/coach/next").json() == {
            "package_id": "coach-old",
            "text": "strongly believe",
            "learning_language": "en",
            "native_language": "en",
            "translation": False,
            "provider": "autodetect",
            "speech_backend": "auto",
        }
        assert prepared(upgraded, "coach-old").json()["status"] == "added"
        [published] = upgraded.get("/api/phrases?language=en").json()["items"]
        details = upgraded.get(f"/api/phrases/{published['id']}").json()
        assert details["lesson_id"] == legacy["id"]
        assert details["source_label"] is None
        publish(upgraded, make_package("next", [lesson("unit-1", "Meetings", [phrase(2)])]))
        [new_import] = upgraded.get(
            "/api/phrases",
            params={"language": "en", "lesson_id": external["id"]},
        ).json()["items"]
        assert new_import["text"] == "Complete phrase number 2."
