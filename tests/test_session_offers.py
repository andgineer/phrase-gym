"""Start delivers what it offers, whatever changes while a phrase is between its steps."""

import random
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import lesson, make_package, phrase, publish
from tests.practice_client import Card, Practice


def two_lessons(client: TestClient, each: int = 1) -> tuple[Practice, str, str]:
    package = make_package(
        lessons=[
            lesson("a", "A", [phrase(index) for index in range(each)]),
            lesson("b", "B", [phrase(index) for index in range(each, 2 * each)]),
        ]
    )
    publish(client, package, unmet=True)
    listed = client.get("/api/lessons?language=en").json()["items"]
    by_title = {item["title"]: item["id"] for item in listed}
    return Practice(client), by_title["A"], by_title["B"]


def offered(practice: Practice, lesson_id: str | None) -> dict[str, int]:
    today = practice.today(lesson_id)
    return {"due": today["due_count"], "new": today["new_count"]}


def play(practice: Practice, state: dict[str, Any], rng: random.Random) -> tuple[dict, list[Card]]:
    rated, cards = {"due": 0, "new": 0}, []
    while card := state["card"]:
        cards.append(card)
        if card["stage"] == "recall":
            rated["new" if card["kind"] == "new" else "due"] += 1
            state = practice.rate(card, rng.choice(["not_yet", "got_it"]))["state"]
        else:
            state = practice.study(card)["state"]
    return rated, cards


@pytest.mark.parametrize("steps", [0, 1])
@pytest.mark.parametrize("kind", ["new", "due"])
@pytest.mark.parametrize("mode", ["daily", "extra"])
def test_choosing_another_lesson_keeps_the_open_phrase_to_its_recall(
    client: TestClient, mode: str, kind: str, steps: int
) -> None:
    practice, first, second = two_lessons(client)
    if kind == "due":
        practice.rate_all_new()
        practice.later(days=5)
    state = practice.daily(first) if mode == "daily" else practice.extra(first)["state"]
    card = state["card"]
    for _ in range(steps if kind == "new" else 0):
        card = practice.study(card)["state"]["card"]
    assert offered(practice, second) == {"due": 0, "new": 0} | {kind: 2}
    rated, cards = play(practice, practice.daily(second), random.Random(1))
    assert rated == {"due": 0, "new": 0} | {kind: 2}
    assert {shown["mode"] for shown in cards} == {mode}
    # The other lesson's phrase still comes between the easier puzzle and its recall.
    own = [at for at, shown in enumerate(cards) if shown["phrase_id"] == card["phrase_id"]]
    assert own[-1] - own[-2] > 1


def test_moving_the_open_phrase_to_another_lesson_keeps_its_recall(client: TestClient) -> None:
    practice, first, second = two_lessons(client)
    card = practice.daily(first)["card"]
    moved = client.patch(f"/api/phrases/{card['phrase_id']}/lesson", json={"lesson_id": second})
    assert moved.status_code == 200, moved.text
    assert offered(practice, first) == {"due": 0, "new": 1}
    rated, _ = play(practice, practice.daily(first), random.Random(1))
    assert rated == {"due": 0, "new": 1}


@pytest.mark.parametrize("kind", ["new", "due"])
def test_a_limit_lowered_to_zero_keeps_the_open_phrase_to_its_recall(
    client: TestClient, kind: str
) -> None:
    practice, _, _ = two_lessons(client)
    if kind == "due":
        practice.rate_all_new()
        practice.later(days=5)
    practice.card()
    practice.set_limits(*((1, 0) if kind == "new" else (0, 1)))
    assert offered(practice, None) == {"due": 0, "new": 0} | {kind: 1}
    rated, _ = play(practice, practice.daily(), random.Random(1))
    assert rated == {"due": 0, "new": 0} | {kind: 1}


@pytest.mark.parametrize("whole_lesson", [False, True])
@pytest.mark.parametrize("change", ["lesson", "limit", None])
def test_deleting_the_open_card_keeps_a_begun_phrase_to_its_recall(
    client: TestClient, change: str | None, whole_lesson: bool
) -> None:
    package = make_package(
        lessons=[lesson(key, key.upper(), [phrase(at)]) for at, key in enumerate("abc")]
    )
    publish(client, package, unmet=True)
    practice = Practice(client)
    listed = client.get("/api/lessons?language=en").json()["items"]
    lessons = {item["id"] for item in listed}
    begun = practice.card()
    opened = practice.study(practice.study(begun)["state"]["card"])["state"]["card"]
    begun_lesson = practice.phrase(begun["phrase_id"])["lesson_id"]
    opened_lesson = practice.phrase(opened["phrase_id"])["lesson_id"]
    [other_lesson] = lessons - {begun_lesson, opened_lesson}
    chosen = other_lesson if change == "lesson" else None
    if change == "limit":
        practice.set_limits(1, 0)
    practice.daily(chosen)
    if whole_lesson:
        path = f"/api/lessons/{opened_lesson}"
        confirmation = client.request("DELETE", path).json()["confirmation"]
        deleted = client.request("DELETE", path, json={"confirmation": confirmation})
    else:
        deleted = client.delete(f"/api/phrases/{opened['phrase_id']}")
    assert deleted.status_code == 200, deleted.text
    expected = {"due": 0, "new": 1 if change == "limit" else 2}
    assert offered(practice, chosen) == expected
    rated, cards = play(practice, practice.daily(chosen), random.Random(1))
    assert rated == expected
    own = [shown["stage"] for shown in cards if shown["phrase_id"] == begun["phrase_id"]]
    assert own == ["recall"]


def test_deleting_an_open_card_with_nothing_begun_offers_only_the_chosen_lesson(
    client: TestClient,
) -> None:
    publish(
        client,
        make_package(lessons=[lesson(key, key, [phrase(at)]) for at, key in enumerate("ab")]),
        unmet=True,
    )
    practice = Practice(client)
    card = practice.card()
    emptied = practice.phrase(card["phrase_id"])["lesson_id"]
    client.delete(f"/api/phrases/{card['phrase_id']}").raise_for_status()
    assert client.get("/api/practice/current?language=en").json()["card"] is None
    assert offered(practice, emptied) == {"due": 0, "new": 0}


def test_a_skipped_recall_is_not_held_after_a_lesson_change(client: TestClient) -> None:
    practice, first, second = two_lessons(client)
    rebuilt = practice.study(practice.study(practice.daily(first)["card"])["state"]["card"])
    recall = rebuilt["state"]["card"]
    assert recall["stage"] == "recall"
    assert practice.finish(recall, "skipped")["state"]["card"] is None
    assert offered(practice, second) == {"due": 0, "new": 1}
    rated, _ = play(practice, practice.daily(second), random.Random(1))
    assert rated == {"due": 0, "new": 1}


@pytest.mark.parametrize("seed", range(10))
def test_start_delivers_what_it_offers_through_many_days(client: TestClient, seed: int) -> None:
    rng = random.Random(seed)
    practice, *lessons = two_lessons(client, 8)
    practice.rng.seed(seed)
    choices = [None, *lessons]
    for _ in range(15):
        practice.set_limits(rng.randint(0, 3), rng.randint(1, 4))
        if rng.random() < 0.3:
            practice.extra(rng.choice(choices))
        for _ in range(rng.randint(0, 3)):
            card = practice.daily(rng.choice(choices))["card"]
            for _ in range(rng.randint(0, 3)):
                if not card:
                    break
                chance = rng.random()
                if chance < 0.15:
                    card = practice.finish(card, "skipped")["state"]["card"]
                elif chance < 0.2:
                    client.delete(f"/api/phrases/{card['phrase_id']}").raise_for_status()
                    card = client.get("/api/practice/current?language=en").json()["card"]
                elif card["stage"] != "recall":
                    card = practice.study(card)["state"]["card"]
        practice.set_limits(rng.randint(0, 3), rng.randint(1, 4))
        chosen = rng.choice(choices)
        promised = offered(practice, chosen)
        rated, _ = play(practice, practice.daily(chosen), rng)
        assert rated == promised
        practice.later(days=rng.choice([1, 2, 7]))
