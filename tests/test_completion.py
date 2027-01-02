import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from fsrs import Card as FsrsCard
from fsrs import Rating as FsrsRating
from fsrs import Scheduler

import phrase_gym.server.completion as completion
from phrase_gym.server.app import create_app
from tests.phrase_packages import Package, lesson, make_package, phrase, publish
from tests.practice_client import Card, Practice


@pytest.fixture
def practice(client: TestClient, package: Package) -> Practice:
    publish(client, package)
    return Practice(client)


def recall(practice: Practice) -> Card:
    practice.rate_all_new()
    practice.later(days=1)
    card = practice.reach_recall()
    assert card["kind"] == "recall"
    return card


def test_recall_front_withholds_answer_and_a_rating_needs_reveal(practice: Practice) -> None:
    card = recall(practice)
    assert card["answer"] is None and card["recordings"] == [] and not card["revealed"]
    assert card["prompt"]["meaning"].startswith("Meeting situation number")
    assert practice.complete(card, "got_it").status_code == 409
    assert practice.complete(card, "not_yet").status_code == 409
    revealed = practice.reveal(card)
    assert revealed["answer"]["text"].startswith("Complete phrase number")
    assert revealed["view_token"] == card["view_token"]
    assert practice.log()[-1]["kind"] == "new"


def test_first_grade_updates_fsrs_due_and_last_review_together(practice: Practice) -> None:
    card = recall(practice)
    before = practice.phrase(card["phrase_id"])
    practice.reveal(card)
    receipt = practice.finish(card, "effort")["receipt"]
    assert receipt["rating"] == "effort" and receipt["fsrs_updated"] is True
    after = practice.phrase(card["phrase_id"])
    assert after["last_review"] == practice.now.isoformat()
    assert after["fsrs_json"] and json.loads(after["fsrs_json"])["due"] == after["due_at"]
    assert after["due_at"] > before["due_at"] and after["due_at"] >= "2026-10-29T23:00:00+00:00"
    assert after["studied_at"] == before["studied_at"]
    row = practice.log()[-1]
    assert (row["kind"], row["rating"], row["fsrs_updated"], row["mode"]) == (
        "recall",
        "effort",
        1,
        "daily",
    )


def test_repeated_same_day_grade_records_practice_without_fsrs(practice: Practice) -> None:
    card = recall(practice)
    earlier = practice.now.replace(hour=8).isoformat()
    with practice.database.write() as connection:
        connection.execute(
            "UPDATE phrases SET last_review=? WHERE id=?", (earlier, card["phrase_id"])
        )
    before = practice.phrase(card["phrase_id"])
    practice.reveal(card)
    receipt = practice.finish(card, "not_yet")["receipt"]
    assert receipt["rating"] == "not_yet" and receipt["fsrs_updated"] is False
    assert practice.phrase(card["phrase_id"]) == before
    assert practice.log()[-1]["fsrs_updated"] == 0


def test_failed_save_rolls_back_and_the_same_id_retries(
    practice: Practice, monkeypatch: pytest.MonkeyPatch
) -> None:
    card = recall(practice)
    practice.reveal(card)
    before = practice.phrase(card["phrase_id"])
    log_before = practice.log()
    original = completion.advance

    def fail(*args: object) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(completion, "advance", fail)
    completion_id = str(uuid4())
    with pytest.raises(RuntimeError, match="disk full"):
        practice.complete(card, "got_it", completion_id)
    assert practice.phrase(card["phrase_id"]) == before
    assert practice.log() == log_before
    assert practice.rows("SELECT * FROM operations WHERE id=?", completion_id) == []
    assert practice.daily()["card"]["view_token"] == card["view_token"]
    monkeypatch.setattr(completion, "advance", original)
    result = practice.finish(card, "got_it", completion_id)
    assert result["replayed"] is False and result["receipt"]["fsrs_updated"] is True
    assert len(practice.log()) == len(log_before) + 1


def test_open_reveal_and_abandon_write_no_log_rows(practice: Practice) -> None:
    card = recall(practice)
    rows = len(practice.log())
    practice.reveal(card)
    assert practice.card() == practice.reveal(card)
    practice.later(days=1)
    reopened = practice.card()
    assert reopened["view_token"] != card["view_token"]
    assert practice.action("reveal", card).status_code == 409
    assert len(practice.log()) == rows


def test_view_tokens_are_fresh_for_every_appearance(practice: Practice) -> None:
    tokens = []
    state = practice.daily()
    resumed = practice.daily()["card"]
    assert resumed["view_token"] == state["card"]["view_token"]
    shown = set()
    while state["card"]:
        tokens.append(state["card"]["view_token"])
        shown.add(state["card"]["phrase_id"])
        state = practice.rate(state["card"], "not_yet")["state"]
    assert len(tokens) == len(set(tokens)) == len(shown) == 5
    practice.later(days=1)
    again = practice.card()
    assert again["phrase_id"] in shown
    assert again["view_token"] not in tokens


def test_stale_tab_actions_conflict_even_with_new_ids(practice: Practice) -> None:
    old = practice.card()
    practice.rate(old, "not_yet")
    current = practice.card()
    rows = practice.log()
    assert practice.complete(old, "not_yet").status_code == 409
    assert practice.action("reveal", old).status_code == 409
    mismatched = {**current, "phrase_id": old["phrase_id"]}
    assert practice.complete(mismatched, "not_yet").status_code == 409
    assert practice.log() == rows
    assert practice.card() == current


def test_exact_retry_returns_the_original_receipt_after_advances_and_restart(
    practice: Practice, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = practice.card()
    completion_id = str(uuid4())
    original = practice.rate(first, "not_yet", completion_id)
    state = original["state"]
    for _ in range(2):
        state = practice.rate(state["card"], "not_yet")["state"]
    current = practice.card()
    replay = practice.finish(first, "not_yet", completion_id)
    assert replay == {
        "receipt": original["receipt"],
        "replayed": True,
        "state": None,
        "counts": None,
    }
    assert practice.card() == current
    assert len(practice.log()) == 3
    with TestClient(create_app()) as restarted:
        retried = Practice(restarted, practice.now)
        assert retried.finish(first, "not_yet", completion_id)["receipt"] == original["receipt"]
        assert retried.complete(first, "skipped", completion_id).status_code == 409
        assert retried.complete(current, "got_it", completion_id).status_code == 409
        assert len(retried.log()) == 3


def test_deleting_the_open_phrase_invalidates_its_view_without_a_log_row(
    client: TestClient,
) -> None:
    publish(client, make_package(lessons=[lesson("unit", "Unit", [phrase(1), phrase(2)])]))
    practice = Practice(client)
    first = practice.card()
    first_text = practice.sentences(first["phrase_id"])[0]["text"]
    practice.rate(first, "not_yet")
    open_card = practice.card()
    assert client.delete(f"/api/phrases/{open_card['phrase_id']}").status_code == 200
    assert practice.complete(open_card, "not_yet").status_code == 409
    assert practice.daily()["card"] is None
    assert len(practice.log()) == 1
    assert client.delete(f"/api/phrases/{first['phrase_id']}").status_code == 200
    kept = practice.log()[0]
    assert kept["phrase_id"] is None
    assert (kept["sentence_text"], kept["lesson_title"]) == (first_text, "Unit")


@pytest.mark.parametrize(
    "outcome, rating",
    [
        ("not_yet", FsrsRating.Again),
        ("effort", FsrsRating.Hard),
        ("got_it", FsrsRating.Good),
        ("easy", FsrsRating.Easy),
    ],
)
def test_ratings_reach_fsrs_and_survive_in_facts(
    practice: Practice, outcome: str, rating: FsrsRating
) -> None:
    card = practice.card()
    practice.reveal(card)
    receipt = practice.finish(card, outcome)["receipt"]
    assert receipt["kind"] == "new" and receipt["rating"] == outcome and receipt["fsrs_updated"]
    saved = json.loads(practice.phrase(card["phrase_id"])["fsrs_json"])
    expected, _ = Scheduler(
        learning_steps=(), relearning_steps=(), enable_fuzzing=False
    ).review_card(FsrsCard(), rating, review_datetime=practice.now)
    assert saved["stability"] == expected.stability
    assert saved["difficulty"] == expected.difficulty
    facts = practice.client.get("/api/practice/facts?language=en").json()
    assert facts["today"]["new_attempts"] == 1 and facts["today"]["recalls"] == 0
    assert facts["today"][outcome] == facts["work"][outcome] == 1
    assert practice.log()[-1]["rating"] == outcome


def test_grading_a_passed_card_logs_the_grade_without_advancing(
    practice: Practice,
) -> None:
    card = practice.card()
    practice.reveal(card)
    skipped = practice.finish(card, "skipped")
    completion_id = skipped["receipt"]["completion_id"]
    payload = {"completion_id": completion_id, "rating": "effort"}
    path = "/api/practice/grade-skipped"
    assert practice.phrase(card["phrase_id"])["last_review"] is None
    assert practice.log() == []
    assert skipped["state"]["progress"]["new_completed"] == 0

    result = practice.client.post(path, json=payload)
    assert result.status_code == 200
    grade = result.json()
    assert grade["receipt"] == skipped["receipt"] | {
        "rating": "effort",
        "skipped": False,
        "fsrs_updated": True,
    }
    assert grade["progress"]["new_completed"] == 1
    assert practice.client.get("/api/practice/current?language=en").json() == skipped["state"] | {
        "progress": grade["progress"],
    }
    [logged] = practice.log()
    assert (logged["id"], logged["rating"]) == (completion_id, "effort")
    scheduled = practice.phrase(card["phrase_id"])
    assert scheduled["last_review"] == practice.now.isoformat()
    assert scheduled["fsrs_json"]
    practice.later(minutes=10)
    assert practice.client.post(path, json=payload).json() == grade
    assert practice.client.post(path, json=payload | {"rating": "easy"}).status_code == 409
    assert practice.phrase(card["phrase_id"]) == scheduled
    assert practice.finish(card, "skipped", completion_id)["receipt"] == skipped["receipt"]


@pytest.mark.parametrize("revealed", [False, True])
def test_grading_skip_requires_reveal_and_the_same_learning_day(
    practice: Practice, revealed: bool
) -> None:
    card = practice.card()
    if revealed:
        practice.reveal(card)
    skipped = practice.finish(card, "skipped")["receipt"]
    if revealed:
        practice.later(days=1)
    response = practice.client.post(
        "/api/practice/grade-skipped",
        json={"completion_id": skipped["completion_id"], "rating": "got_it"},
    )
    assert response.status_code == 409
    assert practice.phrase(card["phrase_id"])["last_review"] is None
    assert practice.log() == []


def entry(practice: Practice, lesson_id: str | None = None) -> dict:
    today = practice.today(lesson_id)
    return {"language": "en", "lesson_id": lesson_id, "today": today, "facts": practice.facts()}


def test_every_finished_step_answers_with_what_the_entry_then_shows(practice: Practice) -> None:
    steps = 0
    while card := practice.daily()["card"]:
        practice.reveal(card)
        outcome = "got_it" if card["stage"] == "recall" else "continued"
        assert practice.finish(card, outcome)["counts"] == entry(practice)
        steps += 1
    assert steps > 3


def test_counts_belong_to_the_chosen_lesson_and_follow_a_late_grade(practice: Practice) -> None:
    lesson_id = practice.rows("SELECT lesson_id FROM phrases LIMIT 1")[0]["lesson_id"]
    card = practice.reach_recall(lesson_id)
    practice.reveal(card)
    completion_id = str(uuid4())
    skipped = practice.finish(card, "skipped", completion_id)
    assert skipped["counts"] == entry(practice, lesson_id)
    replay = practice.finish(card, "skipped", completion_id)
    assert replay["replayed"] and replay["counts"] is None
    graded = practice.client.post(
        "/api/practice/grade-skipped",
        json={"completion_id": completion_id, "rating": "got_it"},
    ).json()
    assert graded["counts"] == entry(practice, lesson_id)
