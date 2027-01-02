"""Discover, Reconstruct and Recall: what each step shows, and what never reaches the schedule."""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from tests.phrase_packages import lesson, make_package, phrase, publish, sentence, upload_take
from tests.practice_client import Card, Practice

FENCE = "I'm still on the fence about moving."
STAGES = ["discover", "reconstruct", "recall"]


def fence(**changes: object) -> dict[str, object]:
    return {
        "target": "on the fence",
        "sentences": [
            sentence(
                FENCE,
                "on the fence",
                meaning="Undecided",
                hints=["three words"],
                easier=[{"hidden": [{"text": "fence"}], "hints": ["between two gardens"]}],
                **changes,
            )
        ],
    }


def unmet(client: TestClient, *items: dict[str, object], count: int = 0) -> Practice:
    phrases = [phrase(index, **item) for index, item in enumerate(items)]
    phrases += [phrase(index) for index in range(len(items), len(items) + count)]
    publish(client, make_package(lessons=[lesson("steps", "Steps", phrases)]), unmet=True)
    return Practice(client)


def open_as(practice: Practice, mode: str) -> Card:
    if mode == "daily":
        return practice.card()
    if mode == "extra":
        return practice.extra()["state"]["card"]
    return practice.practise(practice.rows("SELECT id FROM phrases")[0]["id"])


def untouched(practice: Practice) -> bool:
    """No grade, schedule or daily count has come from anything done so far."""
    progress = practice.daily()["progress"]
    scheduled = practice.rows("SELECT id FROM phrases WHERE fsrs_json IS NOT NULL OR studied_at")
    return not (practice.log() or scheduled or progress["new_completed"])


@pytest.mark.parametrize("mode", ["daily", "extra", "practice"])
def test_a_single_item_goes_from_full_example_to_its_first_grade(
    client: TestClient, mode: str
) -> None:
    practice = unmet(client, fence())
    example = open_as(practice, mode)
    assert (example["mode"], example["kind"], example["stage"]) == (mode, "new", "discover")
    assert example["revealed"] and example["return_days"] is None
    assert (example["prompt"]["text"], example["prompt"]["meaning"]) == (FENCE, "Undecided")
    assert example["hint"] is None
    assert example["answer"]["text"] == FENCE
    assert example["answer"]["parts"] == [
        {"text": "I'm still ", "target": False},
        {"text": "on the fence", "target": True},
        {"text": " about moving.", "target": False},
    ]

    puzzle = practice.finish(example, "continued")["state"]["card"]
    assert (puzzle["mode"], puzzle["stage"], puzzle["revealed"]) == (mode, "reconstruct", False)
    assert puzzle["prompt"]["text"] == "I'm still on the __________ about moving."
    assert (puzzle["hint"], puzzle["answer"]) == ("between two gardens", None)
    revealed = practice.reveal(puzzle)
    assert revealed["answer"]["text"] == FENCE and revealed["return_days"] is None

    step = practice.finish(puzzle, "continued")
    assert step["receipt"] | {"completion_id": "", "phrase_id": "", "sentence_id": ""} == {
        "completion_id": "",
        "phrase_id": "",
        "sentence_id": "",
        "learning_date": "2026-10-28",
        "mode": mode,
        "kind": "new",
        "stage": "reconstruct",
        "rating": None,
        "skipped": False,
        "fsrs_updated": False,
    }
    recall = step["state"]["card"]
    assert (recall["mode"], recall["kind"], recall["stage"]) == (mode, "new", "recall")
    assert recall["prompt"]["text"] == "I'm still __________ about moving."
    assert recall["phrase_id"] == example["phrase_id"]
    assert len({card["view_token"] for card in (example, puzzle, recall)}) == len(STAGES)
    assert practice.log() == []
    assert practice.phrase(example["phrase_id"])["fsrs_json"] is None
    assert step["state"]["progress"]["new_completed"] == 0

    assert practice.reveal(recall)["return_days"]
    graded = practice.finish(recall, "got_it")
    assert graded["receipt"]["fsrs_updated"] and graded["state"]["card"] is None
    assert [(row["kind"], row["mode"]) for row in practice.log()] == [("new", mode)]


def test_other_items_come_between_a_puzzle_and_its_recall(client: TestClient) -> None:
    practice = unmet(client, count=6)
    practice.set_limits(due=1, new=2)
    seen = []
    state = practice.daily()
    while card := state["card"]:
        seen.append((card["phrase_id"], card["stage"]))
        assert practice.today()["new_count"] == 2 - state["progress"]["new_completed"]
        step = practice.rate(card, "got_it") if card["stage"] == "recall" else practice.study(card)
        state = step["state"]
    first, second = dict.fromkeys(phrase_id for phrase_id, _ in seen)
    assert seen[:4] == [
        (first, "discover"),
        (first, "reconstruct"),
        (second, "discover"),
        (second, "reconstruct"),
    ]
    # With no third slot, the first item is the only other one left.
    assert seen[4:] == [(first, "recall"), (second, "recall")]
    assert state["progress"]["new_completed"] == 2
    assert len(practice.log()) == 2


@pytest.mark.parametrize("seed", range(6))
def test_a_due_item_comes_before_the_recall_of_a_new_one(client: TestClient, seed: int) -> None:
    practice = unmet(client, count=2)
    practice.rng.seed(seed)
    fresh, due = practice.rows("SELECT id FROM phrases ORDER BY position")
    practice.make_due(due["id"])
    state = practice.daily()
    order = []
    while card := state["card"]:
        order.append((card["phrase_id"], card["stage"]))
        learned = card["stage"] == "recall"
        state = (practice.rate(card, "got_it") if learned else practice.study(card))["state"]
    assert order.index((due["id"], "recall")) < order.index((fresh["id"], "recall"))


@pytest.mark.parametrize("mode", ["daily", "extra", "practice"])
def test_every_step_resumes_with_its_puzzle_after_reload_and_restart(
    client: TestClient, mode: str
) -> None:
    several = [
        {"hidden": [{"text": word}], "hints": [f"{word} hint", f"{word} clue"]}
        for word in ("on", "the", "fence")
    ]
    practice = unmet(client, fence())
    with practice.database.write() as connection:
        spans = {"on": [10, 12], "the": [13, 16], "fence": [17, 22]}
        connection.execute(
            'UPDATE sentences SET hints_json=\'["one","two","three"]\', easier_json=?',
            (
                str(
                    [
                        {"hidden": [spans[item["hidden"][0]["text"]]], "hints": item["hints"]}
                        for item in several
                    ]
                ).replace("'", '"'),
            ),
        )
    card = open_as(practice, mode)

    def reopened(service: Practice) -> Card:
        if mode == "practice":
            return service.practise(card["phrase_id"])
        return service.card()

    for stage in STAGES:
        assert card["stage"] == stage
        for _ in range(4):
            assert reopened(practice) == card
        with TestClient(create_app()) as restarted:
            assert reopened(Practice(restarted, practice.now, seed=99)) == card
        revealed = practice.reveal(card)
        assert reopened(practice) == revealed
        assert (revealed["prompt"], revealed["hint"]) == (card["prompt"], card["hint"])
        outcome = "got_it" if stage == "recall" else "continued"
        card = practice.finish(card, outcome)["state"]["card"]
    assert card is None


def test_a_new_day_continues_at_the_step_reached(client: TestClient) -> None:
    practice = unmet(client, fence())
    for stage in STAGES[1:]:
        old = practice.study(practice.card())["state"]["card"]
        practice.later(days=1)
        card = practice.card()
        assert card["stage"] == old["stage"] == stage
        assert card["view_token"] != old["view_token"]
        assert practice.complete(old, "skipped").status_code == 409
    assert practice.log() == []


def test_an_exact_retry_of_continue_never_skips_a_step(client: TestClient) -> None:
    practice = unmet(client, fence())
    example, first_id = practice.card(), str(uuid4())
    original = practice.finish(example, "continued", first_id)
    puzzle = original["state"]["card"]
    for _ in range(2):
        replay = practice.finish(example, "continued", first_id)
        assert replay["replayed"] and replay["receipt"] == original["receipt"]
        assert replay["state"] is replay["counts"] is None
        assert practice.card() == puzzle
    assert practice.complete(example, "skipped", first_id).status_code == 409
    assert practice.complete(example, "continued").status_code == 409
    with TestClient(create_app()) as restarted:
        again = Practice(restarted, practice.now)
        assert again.finish(example, "continued", first_id)["replayed"]
        assert again.card() == puzzle


def test_each_step_accepts_only_its_own_action(client: TestClient) -> None:
    practice = unmet(client, fence())
    example = practice.card()
    assert practice.complete(example, "got_it").status_code == 409
    puzzle = practice.study(example)["state"]["card"]
    assert practice.complete(puzzle, "continued").status_code == 409
    practice.reveal(puzzle)
    assert practice.complete(puzzle, "not_yet").status_code == 409
    recall = practice.finish(puzzle, "continued")["state"]["card"]
    practice.reveal(recall)
    assert practice.complete(recall, "continued").status_code == 409
    assert untouched(practice)


@pytest.mark.parametrize("steps", [0, 1, 2])
def test_skip_and_extra_takes_never_grade_or_move_a_step(client: TestClient, steps: int) -> None:
    practice = unmet(client, fence(), count=1)
    practice.set_limits(due=1, new=1)
    card = practice.card()
    for _ in range(steps):
        card = practice.study(card)["state"]["card"]
    assert card["stage"] == STAGES[steps]
    for _ in range(3):
        assert upload_take(client, card, str(uuid4())).status_code == 200
    practice.reveal(card)
    skipped = practice.finish(card, "skipped")
    assert skipped["receipt"]["skipped"]
    assert skipped["state"]["card"]["phrase_id"] != card["phrase_id"]
    grade = {"completion_id": skipped["receipt"]["completion_id"], "rating": "easy"}
    graded = client.post("/api/practice/grade-skipped", json=grade)
    # Only a skipped recall may still be rated from history.
    assert graded.status_code == (200 if STAGES[steps] == "recall" else 409)
    if STAGES[steps] != "recall":
        assert untouched(practice)
        assert practice.practise(card["phrase_id"])["stage"] == STAGES[steps]


def test_takes_keep_the_step_and_the_front_they_were_made_on(client: TestClient) -> None:
    practice = unmet(client, fence())
    card = practice.card()
    fronts = {}
    for _ in STAGES:
        assert upload_take(client, card, str(uuid4())).status_code == 200
        fronts[card["stage"]] = (card["prompt"], card["hint"])
        if card["stage"] != "recall":
            card = practice.study(card)["state"]["card"]
    history = client.get(f"/api/sentences/{card['sentence_id']}/recordings").json()["items"]
    assert {take["stage"]: (take["prompt"], take["hint"]) for take in history} == fronts
    # A full example has no gaps, and a puzzle is never the full example.
    whole, _ = fronts["discover"]
    for wrong in ({"stage": "discover"}, {"prompt": whole}):
        assert upload_take(client, card, str(uuid4()), **wrong).status_code == 409


def test_a_take_kept_since_before_the_steps_still_uploads(client: TestClient) -> None:
    practice = unmet(client, fence())
    card = practice.study(practice.card())["state"]["card"]
    del card["stage"]
    body = {"id": str(uuid4()), "captured_at": "2026-10-28T10:00:00+00:00", "complete": True}
    body |= {key: card[key] for key in ("phrase_id", "sentence_id", "view_token", "mode", "kind")}
    body |= {"prompt": card["prompt"], "hint": card["hint"], "mime_type": "audio/webm"}
    assert client.post("/api/recordings", json=body | {"audio_base64": "dGFrZQ=="}).is_success


def two_lines(*easier: list[dict[str, object]]) -> dict[str, object]:
    texts = ["We leave by five at the latest.", "Call me by noon at the latest."]
    return {
        "target": "at the latest",
        "sentences": [
            sentence(text, "at the latest", sentence_id=f"s{at}", hints=["not after"], easier=own)
            for at, (text, own) in enumerate(zip(texts, easier, strict=False))
        ],
    }


def easier(wording: str, *hints: str) -> dict[str, object]:
    return {"hidden": [{"text": wording}], "hints": list(hints)}


def test_success_varies_the_sentence_and_a_miss_restores_help(client: TestClient) -> None:
    practice = unmet(client, two_lines([easier("latest", "l…")], [easier("latest", "l…")]))
    first = practice.reach_recall()
    learned_on = first["sentence_id"]
    assert learned_on == practice.sentences(first["phrase_id"])[0]["id"]
    practice.rate(first, "got_it")

    practice.later(days=30)
    varied = practice.card()
    assert (varied["kind"], varied["stage"]) == ("recall", "recall")
    assert varied["sentence_id"] != learned_on
    practice.rate(varied, "not_yet")

    practice.later(days=30)
    assert practice.today()["due_count"] == 1
    helped = practice.card()
    assert (helped["kind"], helped["stage"]) == ("recall", "reconstruct")
    assert helped["sentence_id"] == varied["sentence_id"]
    assert helped["prompt"]["text"].endswith("at the __________.")
    log = practice.log()
    after = practice.study(helped)["state"]
    assert practice.log() == log and after["progress"]["due_completed"] == 0
    recall = after["card"]
    assert (recall["stage"], recall["sentence_id"]) == ("recall", helped["sentence_id"])
    assert recall["prompt"]["text"].endswith("by noon __________.")
    done = practice.rate(recall, "effort")["state"]
    assert done["card"] is None and done["progress"]["due_completed"] == 1

    practice.later(days=30)
    recovered = practice.card()
    assert recovered["stage"] == "recall"
    assert recovered["sentence_id"] != recall["sentence_id"]


@pytest.mark.parametrize(
    "item",
    [
        two_lines([easier("latest", "l…"), easier("at", "a…")]),
        two_lines([easier("latest", "l…", "opposite of soonest")]),
        two_lines([easier("latest", "l…")], [easier("latest", "l…")]),
        two_lines([easier("latest", "l…")], [easier("latest", "la…"), easier("at", "a…")]),
    ],
    ids=["another puzzle", "another hint", "another sentence", "both"],
)
def test_repeated_misses_change_the_support(client: TestClient, item: dict[str, object]) -> None:
    practice = unmet(client, item)
    practice.rate(practice.reach_recall(), "not_yet")
    support = []
    for _ in range(12):
        practice.later(days=20)
        card = practice.card()
        assert card["stage"] == "reconstruct"
        support.append((card["sentence_id"], card["prompt"]["text"], card["hint"]))
        practice.rate(practice.reach_recall(), "not_yet")
    # The first miss keeps the sentence; from the second one on, every visit helps differently.
    assert all(before != after for before, after in zip(support[0:], support[1:], strict=False))


def test_a_sentence_without_easier_puzzles_yields_to_one_that_has_them(client: TestClient) -> None:
    practice = unmet(client, two_lines([easier("latest", "l…")], []))
    practice.rate(practice.reach_recall(), "got_it")
    practice.later(days=30)
    missed = practice.card()
    practice.rate(missed, "not_yet")
    practice.later(days=30)
    helped = practice.card()
    assert helped["sentence_id"] != missed["sentence_id"]
    assert helped["prompt"]["text"] == "We leave by five at the __________."


def test_repeating_a_missed_item_the_same_day_keeps_its_next_help(client: TestClient) -> None:
    practice = unmet(client, fence())
    first = practice.reach_recall()
    practice.rate(first, "not_yet")
    scheduled = practice.phrase(first["phrase_id"])
    repeated = practice.study(practice.practise(first["phrase_id"]))["state"]["card"]
    assert repeated["stage"] == "recall"
    assert practice.rate(repeated, "easy")["receipt"]["fsrs_updated"] is False
    # Leaving right after the easier puzzle does not use the help up either.
    practice.study(practice.practise(first["phrase_id"]))
    after = practice.phrase(first["phrase_id"])
    assert {key: after[key] for key in ("fsrs_json", "due_at", "next_stage", "misses")} == {
        key: scheduled[key] for key in ("fsrs_json", "due_at", "next_stage", "misses")
    }
    practice.later(days=1)
    assert practice.card()["stage"] == "reconstruct"


def test_two_missed_weeks_leave_exactly_the_daily_limits(client: TestClient) -> None:
    practice = unmet(client, count=6)
    practice.set_limits(due=1, new=2)
    practice.rate_all_new()
    assert [row["rating"] for row in practice.log()] == ["not_yet", "not_yet"]
    practice.later(days=14)
    facts = practice.facts()["library"]
    assert (facts["due_count"], facts["new_count"]) == (2, 4)
    today = practice.today()
    assert (today["due_count"], today["new_count"]) == (1, 2)
    rated = []
    state = practice.daily()
    while card := state["card"]:
        learned = card["stage"] == "recall"
        if learned:
            rated.append(card["kind"])
        step = practice.rate(card, "not_yet") if learned else practice.study(card)
        state = step["state"]
    assert sorted(rated) == ["new", "new", "recall"]


def test_a_closing_time_tells_when_the_card_stops_being_current(client: TestClient) -> None:
    practice = unmet(client, fence())
    card = practice.card()
    assert card["closes_at"] == "2026-10-28T23:00:00+00:00"
    practice.now = practice.now.replace(hour=23)
    assert practice.action("reveal", card).status_code == 409


def due_visit(practice: Practice, phrase_id: str) -> Card:
    due = datetime.fromisoformat(practice.phrase(phrase_id)["due_at"])
    practice.now = due + timedelta(hours=1)
    card = practice.card()
    assert card["phrase_id"] == phrase_id
    return card


ALTERNATING = two_lines([easier("latest", "l…")], [easier("latest", "la…")])


def test_practice_after_a_miss_leaves_different_help_for_every_due_visit(
    client: TestClient,
) -> None:
    practice = unmet(client, ALTERNATING)
    first = practice.reach_recall()
    practice.rate(first, "not_yet")
    helped = []
    for _ in range(6):
        repeated = practice.practise(first["phrase_id"])
        assert repeated["stage"] == "reconstruct"
        recall = practice.study(repeated)["state"]["card"]
        assert recall["sentence_id"] == repeated["sentence_id"]
        practice.finish(recall, "skipped")
        card = due_visit(practice, first["phrase_id"])
        assert card["stage"] == "reconstruct"
        helped.append((card["prompt"]["text"], card["hint"]))
        practice.rate(practice.reach_recall(), "not_yet")
    # The first miss returns to the missed sentence; the misses after it change the help.
    changes = zip(helped[1:], helped[2:], strict=False)
    assert all(before != after for before, after in changes)


@pytest.mark.parametrize("outcome", ["skipped", "easy"])
def test_practice_after_success_leaves_the_other_sentence_for_the_due_visit(
    client: TestClient, outcome: str
) -> None:
    practice = unmet(client, ALTERNATING)
    recall = practice.reach_recall()
    phrase_id, last = recall["phrase_id"], recall["sentence_id"]
    practice.rate(recall, "got_it")
    for _ in range(4):
        repeated = practice.practise(phrase_id)
        assert repeated["stage"] == "recall"
        practice.reveal(repeated)
        practice.finish(repeated, outcome)
        card = due_visit(practice, phrase_id)
        assert card["stage"] == "recall" and card["sentence_id"] != last
        last = card["sentence_id"]
        practice.rate(card, "got_it")


def test_unfinished_practice_before_the_due_day_keeps_the_easier_puzzle_waiting(
    client: TestClient,
) -> None:
    practice = unmet(client, ALTERNATING)
    phrase_id = practice.reach_recall()["phrase_id"]
    practice.rate(practice.card(), "easy")
    for rating in ("easy", "easy", "easy", "not_yet"):
        practice.rate(due_visit(practice, phrase_id), rating)
    due = datetime.fromisoformat(practice.phrase(phrase_id)["due_at"])
    practice.later(days=1)
    assert practice.now < due
    kept = (practice.phrase(phrase_id), practice.sentences(phrase_id))
    recall = practice.study(practice.practise(phrase_id))["state"]["card"]
    assert recall["stage"] == "recall"
    practice.finish(recall, "skipped")
    assert (practice.phrase(phrase_id), practice.sentences(phrase_id)) == kept
    assert due_visit(practice, phrase_id)["stage"] == "reconstruct"


def test_an_early_grade_that_reschedules_counts_what_it_was_shown_with(client: TestClient) -> None:
    practice = unmet(client, ALTERNATING)
    phrase_id = practice.reach_recall()["phrase_id"]
    practice.rate(practice.card(), "easy")
    for rating in ("easy", "easy", "easy", "not_yet"):
        practice.rate(due_visit(practice, phrase_id), rating)
    practice.later(days=1)
    helped = practice.practise(phrase_id)
    recall = practice.study(helped)["state"]["card"]
    assert practice.rate(recall, "not_yet")["receipt"]["fsrs_updated"]
    assert practice.phrase(phrase_id)["last_sentence_id"] == helped["sentence_id"]
    [shown] = [row for row in practice.sentences(phrase_id) if row["id"] == helped["sentence_id"]]
    assert (shown["last_easier_puzzle"], shown["last_easier_hint"]) == (1, helped["hint"])
    again = due_visit(practice, phrase_id)
    assert (again["prompt"], again["hint"]) != (helped["prompt"], helped["hint"])
