import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.contracts.languages import LANGUAGE_NAMES
from phrase_gym.server.settings_store import (
    read_settings,
    read_shown_languages,
    write_settings,
)
from phrase_gym.server.storage import Database
from tests.phrase_packages import lesson, make_package, phrase, publish, submit_coach
from tests.practice_client import Practice
from tests.test_learning_languages import finish_daily
from tests.test_schema_upgrade import schema_5_directory

MONDAY = datetime(2026, 11, 2, 9, tzinfo=UTC)


def line(client: TestClient) -> dict:
    response = client.get("/api/languages")
    assert response.status_code == 200, response.text
    return response.json()


def act(client: TestClient, action: str, language: str):
    if action == "delete":
        return client.delete(f"/api/languages/{language}")
    return client.post(f"/api/languages/{language}/{action}")


def german(*lessons: dict[str, object]):
    return make_package("german", list(lessons), language="de")


def test_a_fresh_profile_shows_english_and_german_with_their_names(client: TestClient) -> None:
    current = line(client)
    assert current["shown"] == ["en", "de"]
    assert current["languages"] == [
        {"language": "en", "name": "English", "phrase_count": 0, "waiting_requests": 0},
        {"language": "de", "name": "German", "phrase_count": 0, "waiting_requests": 0},
    ]
    names = [item["name"] for item in current["catalog"]]
    assert names == sorted(names)
    assert {"language": "sr", "name": "Serbian"} in current["catalog"]
    assert len(current["catalog"]) == len(LANGUAGE_NAMES)


def test_any_catalog_language_can_be_added_and_an_empty_hidden_one_leaves_the_list(
    client: TestClient,
) -> None:
    added = act(client, "show", "sr")
    assert added.status_code == 200, added.text
    assert added.json()["shown"] == ["en", "de", "sr"]
    assert added.json()["languages"][2] == {
        "language": "sr",
        "name": "Serbian",
        "phrase_count": 0,
        "waiting_requests": 0,
    }
    assert [item["language"] for item in act(client, "hide", "sr").json()["languages"]] == [
        "en",
        "de",
    ]
    # A hidden language that keeps content stays listed after the shown ones.
    submit_coach(client, "Dobro jutro", "sr").raise_for_status()
    assert [item["language"] for item in line(client)["languages"]] == ["en", "de", "sr"]
    assert line(client)["shown"] == ["en", "de"]
    assert act(client, "show", "xx").status_code == 422


def test_an_upgraded_learner_database_keeps_both_languages_shown(tmp_path: Path) -> None:
    database = Database(schema_5_directory(tmp_path / "data"))
    with database.read() as connection:
        assert read_shown_languages(connection) == ["en", "de"]


def store_line(connection: sqlite3.Connection, shown: list[str]) -> None:
    connection.execute(
        "UPDATE settings SET document=json_set(document, '$.shown_languages', json(?))",
        (json.dumps(shown),),
    )


def test_saving_settings_keeps_the_line_and_unknown_languages_are_ignored(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "data")
    with database.write() as connection:
        store_line(connection, ["de", "xx", "de"])
        assert read_shown_languages(connection) == ["de"]
        settings = read_settings(connection)
        write_settings(connection, settings.model_copy(update={"daily_new_limit": 3}))
        [document] = connection.execute("SELECT document FROM settings").fetchone()
        assert json.loads(document)["shown_languages"] == ["de", "xx", "de"]
        store_line(connection, ["xx"])
        assert read_shown_languages(connection) == ["en", "de"]


def test_hiding_keeps_content_and_showing_again_appends_it(client: TestClient) -> None:
    publish(client, german(lesson("alltag", "Alltag", [phrase(1)])))
    lessons_before = client.get("/api/lessons", params={"language": "de"}).json()
    hidden = act(client, "hide", "de")
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["shown"] == ["en"]
    assert line(client)["shown"] == ["en"]
    assert act(client, "hide", "en").status_code == 409
    assert act(client, "delete", "en").status_code == 409
    assert client.get("/api/lessons", params={"language": "de"}).json() == lessons_before
    assert act(client, "hide", "en").json()["detail"].startswith("English is the only shown")

    act(client, "show", "de").raise_for_status()
    assert act(client, "show", "de").json()["shown"] == ["en", "de"]
    act(client, "hide", "en").raise_for_status()
    assert act(client, "show", "en").json()["shown"] == ["de", "en"]
    assert client.get("/api/lessons", params={"language": "de"}).json() == lessons_before
    assert act(client, "show", "xx").status_code == 422


def test_a_language_with_phrases_cannot_be_deleted(client: TestClient) -> None:
    publish(client, german(lesson("alltag", "Alltag", [phrase(1), phrase(2)])))
    response = act(client, "delete", "de")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "German has 2 phrases. Hide it to keep them, or delete its phrases first."
    )
    assert line(client)["shown"] == ["en", "de"]
    assert line(client)["languages"][1]["phrase_count"] == 2
    assert len(client.get("/api/lessons", params={"language": "de"}).json()["items"]) == 1


@pytest.mark.parametrize("hidden_first", [False, True], ids=["shown", "hidden"])
def test_deleting_an_empty_language_removes_its_lessons_and_state_but_keeps_facts(
    client: TestClient, hidden_first: bool
) -> None:
    practice = Practice(client, now=MONDAY)
    publish(client, make_package(lessons=[lesson("shared", "Shared", [phrase(1)])]))
    publish(
        client,
        german(
            lesson("shared", "Shared", [phrase(2)]),
            lesson("alltag", "Alltag", [phrase(3)]),
        ),
    )
    finish_daily(practice, "de")
    practice.extra(language="de")
    for row in practice.rows("SELECT id FROM phrases WHERE language='de'"):
        client.delete(f"/api/phrases/{row['id']}").raise_for_status()
    facts_before = practice.facts("en")
    log_before = practice.log()
    assert practice.rows("SELECT language FROM extra_targets") == [{"language": "de"}]
    assert practice.rows("SELECT language FROM current_view") == [{"language": "de"}]
    if hidden_first:
        act(client, "hide", "de").raise_for_status()

    response = act(client, "delete", "de")
    assert response.status_code == 200, response.text
    assert response.json()["shown"] == ["en"]
    assert [item["language"] for item in response.json()["languages"]] == ["en"]
    assert practice.rows("SELECT title FROM lessons ORDER BY title") == [{"title": "Shared"}]
    assert practice.rows("SELECT language FROM lesson_languages") == [{"language": "en"}]
    assert practice.rows("SELECT * FROM current_view") == []
    assert practice.rows("SELECT * FROM extra_targets") == []
    assert practice.log() == log_before
    assert {row["language"] for row in log_before} == {"de"}
    facts_after = practice.facts("en")
    assert facts_before["work"]["completions"] == 2
    for fact in ("streak", "week", "work"):
        assert facts_after[fact] == facts_before[fact]
    assert client.get("/api/lessons", params={"language": "de"}).json()["items"] == []

    assert act(client, "show", "de").json()["shown"] == ["en", "de"]
    assert practice.today(language="de")["new_count"] == 0


def test_a_language_with_waiting_coach_requests_is_deleted_only_after_they_finish(
    client: TestClient,
) -> None:
    publish(client, make_package(lessons=[lesson("unit", "Meetings", [phrase(1)])]))
    submit_coach(client, "Tisch", "de").raise_for_status()
    [german_use] = [item for item in line(client)["languages"] if item["language"] == "de"]
    assert german_use == {
        "language": "de",
        "name": "German",
        "phrase_count": 0,
        "waiting_requests": 1,
    }
    refused = act(client, "delete", "de")
    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "1 Coach request is still waiting in German. "
        "Let Coach finish first, or hide the language instead."
    )
    work = client.post("/api/imports/coach/next").json()
    assert work["learning_language"] == "de"
    assert act(client, "delete", "de").status_code == 409
    assert line(client)["shown"] == ["en", "de"]
    assert len(client.get("/api/lessons/destinations", params={"language": "de"}).json()) == 1

    failed = client.post(
        f"/api/imports/{work['package_id']}/failure",
        json={"error": "Test finished", "retry_helps": True},
    )
    assert failed.status_code == 200, failed.text
    assert line(client)["languages"][1]["waiting_requests"] == 0
    deleted = act(client, "delete", "de")
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["shown"] == ["en"]
    assert client.get("/api/lessons/destinations", params={"language": "de"}).json() == []
