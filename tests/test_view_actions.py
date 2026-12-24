from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import Package, lesson, phrase, publish, sentence, upload_take
from tests.practice_client import Practice

HINTS = ["far", "so … good", "up to now"]


@pytest.fixture
def practice(client: TestClient, package: Package) -> Practice:
    line = sentence("So far, so good.", "So far, so good", hints=HINTS)
    package["lessons"] = [
        lesson("small-talk", "Small talk", [phrase(1, target="So far, so good.", sentences=[line])])
    ]
    publish(client, package)
    practice = Practice(client)
    practice.rate_all_new()
    practice.later(days=1)
    return practice


def test_hint_chooses_other_values_and_exact_retries_repeat(practice: Practice) -> None:
    card = practice.card()
    assert card["hint"] is None and card["hint_available"]
    first_hint = practice.choose("hint", card)
    hint_operation = str(uuid4())
    second_hint = practice.choose("hint", card, hint_operation)
    assert {first_hint["hint"], second_hint["hint"]} <= set(HINTS)
    assert second_hint["hint"] != first_hint["hint"]
    assert second_hint["answer"] is None
    later = practice.choose("hint", card)
    assert practice.choose("hint", card, hint_operation)["hint"] == second_hint["hint"]
    assert practice.card()["hint"] == later["hint"]
    assert practice.log()[-1]["kind"] == "new"


def test_new_phrase_offers_a_hint_without_revealing(client: TestClient, package: Package) -> None:
    publish(client, package)
    practice = Practice(client)
    card = practice.card()
    assert card["kind"] == "new"
    hinted = practice.choose("hint", card)
    assert hinted["hint"] and hinted["answer"] is None


def test_takes_keep_their_support_snapshots_and_upload_after_the_view_moves_on(
    practice: Practice,
) -> None:
    client = practice.client
    card = practice.choose("hint", practice.card())
    front_take = str(uuid4())
    assert upload_take(client, card, front_take).status_code == 200
    invented = {**card["prompt"], "text": "Invented __________."}
    assert upload_take(client, card, str(uuid4()), prompt=invented).status_code == 409
    assert upload_take(client, card, str(uuid4()), hint="invented").status_code == 409
    revealed = practice.reveal(card)
    assert [take["id"] for take in revealed["recordings"]] == [front_take]
    practice.finish(card, "got_it")
    progress = practice.daily()["progress"]
    log = practice.log()
    late_take = str(uuid4())
    assert upload_take(client, card, late_take, b"late tail").status_code == 200
    assert practice.daily()["progress"] == progress and practice.log() == log
    history = client.get(f"/api/sentences/{card['sentence_id']}/recordings").json()["items"]
    late = next(item for item in history if item["id"] == late_take)
    snapshot = {key: late[key] for key in ("mode", "kind", "prompt", "hint", "answer")}
    assert snapshot == {
        "mode": "daily",
        "kind": "recall",
        "prompt": card["prompt"],
        "hint": card["hint"],
        "answer": "So far, so good.",
    }
    for unknown in ({"phrase_id": "unknown-phrase-1"}, {"sentence_id": "unknown-sentence-1"}):
        assert upload_take(client, card | unknown, str(uuid4())).status_code == 409
