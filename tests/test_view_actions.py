from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import Package, lesson, phrase, publish, sentence, upload_take
from tests.practice_client import Practice

HINTS = ["far", "so … good"]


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
    practice.reach_recall()
    return practice


def test_takes_keep_their_support_snapshots_and_upload_after_the_view_moves_on(
    practice: Practice,
) -> None:
    client = practice.client
    card = practice.card()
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
    snapshot = {key: late[key] for key in ("mode", "kind", "stage", "prompt", "hint", "answer")}
    assert snapshot == {
        "mode": "daily",
        "kind": "recall",
        "stage": "recall",
        "prompt": card["prompt"],
        "hint": card["hint"],
        "answer": "So far, so good.",
    }
    for unknown in ({"phrase_id": "unknown-phrase-1"}, {"sentence_id": "unknown-sentence-1"}):
        assert upload_take(client, card | unknown, str(uuid4())).status_code == 409
