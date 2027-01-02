"""One learning item with several sentence cards, each with its own answer, audio and takes."""

import base64
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from tests.phrase_packages import (
    deadline_phrase,
    lesson,
    longer_reference,
    make_package,
    numbered_sentence,
    phrase,
    publish,
    references,
    sentence,
    upload_take,
)
from tests.practice_client import Practice

PARCEL = "Please have the parcel ready by five at the latest."
AUDIO = {"s1": longer_reference(0), "s2": longer_reference(50)}
NOON = "You'll need to be out by noon at the latest."


@pytest.fixture
def practice(client: TestClient) -> Practice:
    package = make_package(lessons=[lesson("time", "Time", [deadline_phrase()])])
    publish(client, package, {"at-the-latest": AUDIO})
    return Practice(client)


def next_card(practice: Practice, card: dict[str, Any]) -> dict[str, Any]:
    practice.rate(card, "got_it")
    practice.later(days=30)
    return practice.card()


def takes(client: TestClient, card: dict[str, Any]) -> list[str]:
    page = client.get(f"/api/sentences/{card['sentence_id']}/recordings").json()
    return [item["id"] for item in page["items"]]


def test_an_item_keeps_one_schedule_while_its_sentences_take_turns(practice: Practice) -> None:
    first = practice.card()
    assert first["prompt"] == {
        "text": "Please have the parcel ready by five __________.",
        "meaning": "not after that time",
        "situation": None,
        "partner_line": None,
    }
    second = next_card(practice, first)
    assert second["phrase_id"] == first["phrase_id"]
    assert second["prompt"] == {
        "text": "You'll need to be out by noon __________.",
        "meaning": "no later than that",
        "situation": None,
        "partner_line": "When do we have to leave the flat?",
    }
    assert practice.reveal(second)["answer"]["text"] == NOON
    third = next_card(practice, second)
    assert third["sentence_id"] == first["sentence_id"]
    log = practice.log()
    assert [row["sentence_text"] for row in log] == [PARCEL, NOON]
    assert {row["target"] for row in log} == {"at the latest"}
    [lessons] = practice.client.get("/api/lessons?language=en").json()["items"]
    assert lessons["phrase_count"] == 1


def test_each_sentence_reveals_and_hints_its_own_wording_and_audio(practice: Practice) -> None:
    first = practice.card()
    assert first["hint"] == "at / la..."
    first_answer = practice.reveal(first)["answer"]
    second = next_card(practice, first)
    assert second["hint"] == "the la... / deadline"
    second_answer = practice.reveal(second)["answer"]
    assert (first_answer["text"], second_answer["text"]) == (PARCEL, NOON)
    assert first_answer["target"] == second_answer["target"] == "at the latest"
    for answer, key in ((first_answer, "s1"), (second_answer, "s2")):
        spoken = practice.client.get(answer["reference_url"]).content
        assert spoken == base64.b64decode(AUDIO[key])


def test_the_selected_sentence_survives_a_reload_and_a_restart(practice: Practice) -> None:
    second = next_card(practice, practice.card())
    assert practice.card() == second
    with TestClient(create_app()) as restarted:
        again = Practice(restarted, practice.now).card()
    assert again["sentence_id"] == second["sentence_id"]
    assert again["prompt"] == second["prompt"]


def test_a_late_upload_joins_the_sentence_it_was_recorded_for(practice: Practice) -> None:
    client = practice.client
    first = practice.card()
    second = next_card(practice, first)
    early, late = str(uuid4()), str(uuid4())
    assert upload_take(client, second, early, b"noon take").status_code == 200
    assert upload_take(client, first, late, b"parcel take").status_code == 200
    assert (takes(client, first), takes(client, second)) == ([late], [early])
    assert [take["id"] for take in practice.reveal(second)["recordings"]] == [early]
    history = client.get(f"/api/sentences/{first['sentence_id']}/recordings").json()["items"]
    assert (history[0]["answer"], history[0]["prompt"]) == (PARCEL, first["prompt"])
    crossed = upload_take(client, first | {"sentence_id": second["sentence_id"]}, str(uuid4()))
    assert crossed.status_code == 409


def test_search_finds_the_item_through_every_sentence(practice: Practice) -> None:
    publish(
        practice.client,
        make_package("other", [lesson("other", "Other", [phrase(1)])], "other-source"),
    )

    def found(query: str) -> list[tuple[str, str]]:
        params = {"language": "en", "query": query}
        items = practice.client.get("/api/phrases", params=params).json()["items"]
        return [(item["target"], item["text"]) for item in items]

    assert found("parcel") == [("at the latest", PARCEL)]
    assert found("noon") == [("at the latest", NOON)]
    assert found("latest") == [("at the latest", PARCEL)]
    # A partner line finds the item too, without a sentence of its own to show.
    assert found("leave the flat") == [("at the latest", PARCEL)]


def test_an_item_moves_with_all_its_sentences_and_takes(practice: Practice) -> None:
    client = practice.client
    first = practice.card()
    second = next_card(practice, first)
    for card in (first, second):
        assert upload_take(client, card, str(uuid4())).status_code == 200
    publish(client, make_package("other", [lesson("other", "Other", [phrase(1)])], "other-source"))
    [target] = practice.rows("SELECT id FROM lessons WHERE title='Other'")
    url = f"/api/phrases/{first['phrase_id']}"
    moved = client.patch(f"{url}/lesson", json={"lesson_id": target["id"]})
    assert moved.status_code == 200, moved.text
    details = client.get(url).json()
    assert details["lesson_title"] == "Other"
    assert [item["text"] for item in details["sentences"]] == [PARCEL, NOON]
    for card in (first, second):
        assert len(takes(client, card)) == 1


def test_an_item_is_deleted_with_all_its_sentences(practice: Practice) -> None:
    client = practice.client
    first = practice.card()
    second = next_card(practice, first)
    for card in (first, second):
        assert upload_take(client, card, str(uuid4())).status_code == 200
    phrase_id = first["phrase_id"]
    paths = [row["reference_path"] for row in practice.sentences(phrase_id)]
    sentences = client.get(f"/api/phrases/{phrase_id}").json()["sentences"]
    result = client.delete(f"/api/phrases/{phrase_id}").json()
    assert result == {
        "deleted_text": "at the latest",
        "reference_urls": [sentence["reference_url"] for sentence in sentences],
        "cleanup": {"pending": 0, "error": None},
    }
    assert practice.rows("SELECT * FROM sentences") == []
    assert practice.rows("SELECT * FROM recordings") == []
    assert len(paths) == 2
    folder = practice.database.data_dir
    assert list((folder / "references").iterdir()) == []
    assert list((folder / "recordings").iterdir()) == []
    for card in (first, second):
        assert upload_take(client, card, str(uuid4())).status_code == 410
        assert client.get(f"/api/sentences/{card['sentence_id']}/reference").status_code == 404


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda audio: audio["at-the-latest"].pop("s2"), "missing=['at-the-latest.s2']"),
        (lambda audio: audio.pop("at-the-latest"), "'at-the-latest.s1'"),
        (
            lambda audio: audio["at-the-latest"].update(s3=audio["at-the-latest"]["s1"]),
            "extra=['at-the-latest.s3']",
        ),
        (lambda audio: audio.update(other={}), "extra=['other']"),
        (lambda audio: audio["at-the-latest"].update(s2=""), "at-the-latest.s2: invalid"),
    ],
)
def test_every_sentence_needs_its_own_reference(client: TestClient, change, message: str) -> None:
    package = make_package(lessons=[lesson("time", "Time", [deadline_phrase()])])
    audio = references(package)
    change(audio)
    response = client.post("/api/imports", json={"package": package, "references": audio})
    assert response.status_code == 409
    assert message in response.json()["detail"]
    assert client.get("/api/phrases?language=en").json()["items"] == []


def test_ids_with_dots_never_hide_a_missing_reference(client: TestClient) -> None:
    items = [
        phrase(1, item_id="a", sentences=[numbered_sentence(1, sentence_id="b.c")]),
        phrase(2, item_id="a.b", sentences=[numbered_sentence(2, sentence_id="c")]),
    ]
    package = make_package(lessons=[lesson("dots", "Dots", items)])
    audio = references(package)
    audio["a"] = {}
    response = client.post("/api/imports", json={"package": package, "references": audio})
    assert response.status_code == 409
    assert "missing=['a.b.c'], extra=[]" in response.json()["detail"]
    assert client.get("/api/phrases?language=en").json()["items"] == []
    publish(client, package)
    assert len(client.get("/api/phrases?language=en").json()["items"]) == 2


@pytest.mark.parametrize(
    ("text", "wording"),
    [("Someone relies on it.", "on"), ("The article is about art.", "art")],
)
def test_a_number_beyond_the_whole_words_is_refused(
    client: TestClient, text: str, wording: str
) -> None:
    line = sentence(text, hidden=[{"text": wording, "occurrence": 2}])
    package = make_package(lessons=[lesson("l", "L", [phrase(1, sentences=[line])])])
    body = {"package": package, "references": references(package)}
    response = client.post("/api/imports", json=body)
    assert response.status_code == 422
    assert "has no occurrence 2" in response.text


def test_separate_gaps_come_from_the_spoken_text(client: TestClient) -> None:
    line = sentence("She speaks neither French nor Italian.", "neither", "nor")
    item = phrase(1, target="neither … nor", sentences=[line])
    publish(client, make_package(lessons=[lesson("both", "Both", [item])]))
    practice = Practice(client)
    card = practice.card()
    assert card["prompt"]["text"] == "She speaks __________ French __________ Italian."
    assert practice.reveal(card)["answer"]["text"] == "She speaks neither French nor Italian."
