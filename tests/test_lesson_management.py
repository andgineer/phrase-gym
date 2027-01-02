import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import lesson, make_package, phrase, publish, references, upload_take
from tests.practice_client import Practice
from tests.test_deletion import phrase_files


def lessons(client: TestClient, language: str = "en") -> dict[str, str]:
    return {
        row["title"]: row["id"]
        for row in client.get("/api/lessons/destinations", params={"language": language}).json()
    }


def move(client: TestClient, phrase_id: str, lesson_id: str):
    return client.patch(f"/api/phrases/{phrase_id}/lesson", json={"lesson_id": lesson_id})


def remove(client: TestClient, lesson_id: str, confirmation: str | None = None):
    return client.request(
        "DELETE", f"/api/lessons/{lesson_id}", json={"confirmation": confirmation}
    )


def test_move_preserves_identity_audio_schedule_and_history(client: TestClient) -> None:
    publish(
        client,
        make_package(
            lessons=[
                lesson("one", "Original", [phrase(1)]),
                lesson("two", "Destination", [phrase(2)]),
            ]
        ),
    )
    publish(
        client,
        make_package(
            "german",
            [lesson("three", "German only", [phrase(3)])],
            language="de",
        ),
    )
    origin, target = (lessons(client)[title] for title in ("Original", "Destination"))
    practice = Practice(client)
    card = practice.daily(origin)["card"]
    phrase_id = card["phrase_id"]
    take_id = str(uuid4())
    upload_take(client, card, take_id).raise_for_status()
    practice.rate(card, "not_yet")
    before = practice.phrase(phrase_id)
    assert move(client, phrase_id, lessons(client, "de")["German only"]).status_code == 404
    move(client, phrase_id, target).raise_for_status()
    assert practice.phrase(phrase_id) == before | {"lesson_id": target}
    assert practice.log()[0]["lesson_title"] == "Original"
    details = client.get(f"/api/phrases/{phrase_id}").json()
    assert (details["lesson_title"], details["source_label"]) == (
        "Destination",
        "Course · Meetings",
    )
    assert client.get(details["sentences"][0]["reference_url"]).content.startswith(b"RIFF")
    assert client.get(f"/api/recordings/{take_id}/audio").content == b"complete saved take"
    [found] = client.get("/api/phrases", params={"language": "en", "query": "number 1"}).json()[
        "items"
    ]
    assert found["id"] == phrase_id
    assert found["lesson_title"] == "Destination"
    replacement = make_package("duplicate", [lesson("one", "Original", [phrase(1)])])
    assert (
        client.post(
            "/api/imports",
            json={"package": replacement, "references": references(replacement)},
        ).status_code
        == 409
    )
    practice.later(days=1)
    practice.set_limits(due=20, new=0)
    assert practice.daily(target)["card"]["phrase_id"] == phrase_id


def test_deletion_compares_exact_membership_and_counts_shared_languages(client: TestClient) -> None:
    publish(
        client,
        make_package(
            lessons=[
                lesson("shared", "Shared", [phrase(1)]),
                lesson("other", "Other", [phrase(2)]),
            ]
        ),
    )
    publish(
        client,
        make_package(
            "german",
            [lesson("shared", "Shared", [phrase(3)])],
            language="de",
        ),
    )
    shared, other = (lessons(client)[title] for title in ("Shared", "Other"))
    assert lessons(client, "de") == {"Shared": shared}
    practice = Practice(client)
    card = practice.daily(shared)["card"]
    old = card["phrase_id"]
    upload_take(client, card, str(uuid4())).raise_for_status()
    practice.rate(card, "not_yet")
    paths = phrase_files(practice.database, old)
    preview = remove(client, shared).json()
    assert preview["outcome"] == "confirm"
    assert preview["counts"] == [{"language": "de", "count": 1}, {"language": "en", "count": 1}]

    [replacing] = client.get("/api/phrases", params={"language": "en", "lesson_id": other}).json()[
        "items"
    ]
    move(client, old, other).raise_for_status()
    move(client, replacing["id"], shared).raise_for_status()
    changed = remove(client, shared, preview["confirmation"]).json()
    assert changed["outcome"] == "confirm"
    assert changed["confirmation"] != preview["confirmation"]
    assert changed["counts"] == preview["counts"]
    assert all(path.is_file() for path in paths)
    move(client, old, shared).raise_for_status()
    latest = remove(client, shared, changed["confirmation"]).json()
    assert latest["counts"] == [{"language": "de", "count": 1}, {"language": "en", "count": 2}]

    with practice.database.write() as connection:
        connection.execute(
            "CREATE TRIGGER stop_delete BEFORE DELETE ON lessons "
            "BEGIN SELECT RAISE(ABORT, 'lesson deletion failed'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="lesson deletion failed"):
        remove(client, shared, latest["confirmation"])
    assert lessons(client, "en")["Shared"] == shared
    assert all(path.is_file() for path in paths)
    with practice.database.write() as connection:
        connection.execute("DROP TRIGGER stop_delete")

    sentences = practice.rows(
        "SELECT sentences.id FROM sentences JOIN phrases ON phrases.id=phrase_id WHERE lesson_id=?",
        shared,
    )
    result = remove(client, shared, latest["confirmation"]).json()
    assert result["outcome"] == "deleted"
    assert sorted(result["reference_urls"]) == sorted(
        f"/api/sentences/{row['id']}/reference" for row in sentences
    )
    assert old in result["phrase_ids"]
    assert result["cleanup"] == {"pending": 0, "error": None}
    assert not any(path.exists() for path in paths)
    assert lessons(client, "en") == {"Other": other}
    assert lessons(client, "de") == {}
    assert (
        client.get("/api/lessons", params={"language": "en", "lesson_id": shared}).json()[
            "selected"
        ]
        is None
    )
    assert practice.log()[0]["lesson_title"] == "Shared"
    assert practice.log()[0]["phrase_id"] is None

    assert remove(client, other).json()["outcome"] == "deleted"
    assert lessons(client) == {}
