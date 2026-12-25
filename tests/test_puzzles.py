"""Which puzzle and hint a learner meets, chosen on the server from stored content alone."""

import random
from collections import Counter
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from phrase_gym.server.practice_views import Appearance, load_view, show_phrase
from phrase_gym.server.puzzles import Support, choose
from phrase_gym.server.records import PhraseRecord, fetch_one
from tests.phrase_packages import lesson, make_package, phrase, publish, sentence, upload_take
from tests.practice_client import Card, Practice


def easier(*hidden: str, hints: list[str]) -> dict[str, Any]:
    return {"hidden": [{"text": part} for part in hidden], "hints": hints}


KEY = {
    "target": "der Schlüssel",
    "sentences": [
        sentence(
            "Wo ist der Schlüssel?",
            "der Schlüssel",
            meaning="Где ключ?",
            hints=["артикль + Sch…"],
            easier=[easier("der", "üssel", hints=["артикль + Sch…"])],
        )
    ],
}
NEITHER = {
    "target": "neither … nor",
    "sentences": [
        sentence(
            "She speaks neither French nor Italian.",
            "neither",
            "nor",
            meaning="She doesn't speak either language",
            hints=["n… / n…"],
            easier=[easier("nor", hints=["n… / n…"])],
        )
    ],
}
GARDENS = "picture sitting between two gardens"
FENCE = {
    "target": "on the fence",
    "sentences": [
        sentence(
            "I'm still on the fence about moving.",
            "on the fence",
            meaning="Undecided",
            hints=[GARDENS],
            easier=[easier("fence", hints=[GARDENS])],
        )
    ],
}
GRANTED = {
    "target": "take it for granted",
    "sentences": [
        sentence(
            "Don't take it for granted.",
            "take it for granted",
            meaning="Remember how much it is worth",
            hints=["t… · gr…", "four words", "a gift nobody thanks for"],
            easier=[
                easier("it", "for", hints=["Two short words"]),
                easier("take", "granted", hints=["t… · gr…", "a gift nobody thanks for"]),
                easier("granted", hints=["gr…", "a gift nobody thanks for"]),
            ],
        )
    ],
}


def practised(client: TestClient, item: dict[str, Any], language: str = "en") -> Practice:
    package = make_package(lessons=[lesson("puzzles", "Puzzles", [phrase(1, **item)])])
    package["learning_language"] = language
    if language == "de":
        package["meaning_language"] = "ru"
    publish(client, package)
    return Practice(client)


def shown(practice: Practice, support: Support, language: str = "en") -> Card:
    """The card after another appearance that asks for this much support."""
    phrase_id = practice.card(language=language)["phrase_id"]
    with practice.database.write() as connection:
        found = fetch_one(
            connection, PhraseRecord, "SELECT * FROM phrases WHERE id=?", (phrase_id,)
        )
        assert found
        show_phrase(connection, found, Appearance("recall", support), practice.rng)
    return practice.card(language=language)


@pytest.mark.parametrize(
    ("item", "language", "easy", "full", "clue", "answer"),
    [
        (
            KEY,
            "de",
            "Wo ist ___ Schl_____?",
            "Wo ist __________?",
            ("Где ключ?", "артикль + Sch…"),
            ("Wo ist der Schlüssel?", "der Schlüssel"),
        ),
        (
            NEITHER,
            "en",
            "She speaks neither French __________ Italian.",
            "She speaks __________ French __________ Italian.",
            ("She doesn't speak either language", "n… / n…"),
            ("She speaks neither French nor Italian.", "neither … nor"),
        ),
        (
            FENCE,
            "en",
            "I'm still on the __________ about moving.",
            "I'm still __________ about moving.",
            ("Undecided", GARDENS),
            ("I'm still on the fence about moving.", "on the fence"),
        ),
    ],
)
def test_easier_and_full_puzzles_share_one_clue_and_one_answer(
    client: TestClient,
    item: dict[str, Any],
    language: str,
    easy: str,
    full: str,
    clue: tuple[str, str],
    answer: tuple[str, str],
) -> None:
    practice = practised(client, item, language)
    supports: list[tuple[Support, str]] = [("easier", easy), ("full", full), ("easier", easy)]
    for support, text in supports:
        card = shown(practice, support, language)
        assert (card["prompt"]["text"], card["revealed"], card["answer"]) == (text, False, None)
        assert (card["prompt"]["meaning"], card["hint"]) == clue
        revealed = practice.reveal(card)
        assert (revealed["answer"]["text"], revealed["answer"]["target"]) == answer
        assert (revealed["prompt"], revealed["hint"]) == (card["prompt"], card["hint"])


def test_a_first_meeting_is_easier_and_a_return_asks_for_full_recall(client: TestClient) -> None:
    practice = practised(client, FENCE)
    first = practice.card()
    assert (first["kind"], first["prompt"]["text"]) == (
        "new",
        "I'm still on the __________ about moving.",
    )
    practice.rate(first, "got_it")
    practice.later(days=30)
    returned = practice.card()
    assert (returned["kind"], returned["prompt"]["text"]) == (
        "recall",
        "I'm still __________ about moving.",
    )
    assert practice.practise(first["phrase_id"])["prompt"] == returned["prompt"]


def test_without_an_easier_puzzle_the_learner_gets_full_recall(client: TestClient) -> None:
    line = sentence("So far, so good.", "So far, so good", hints=["far", "thumbs up"])
    practice = practised(client, {"target": "So far, so good.", "sentences": [line]})
    for support in ("easier", "full"):
        assert shown(practice, support)["prompt"]["text"] == "__________."


def test_puzzles_and_hints_vary_without_an_immediate_repeat(client: TestClient) -> None:
    practice = practised(client, GRANTED)
    for support in ("easier", "full"):
        cards = [shown(practice, support) for _ in range(40)]
        pairs = list(zip(cards, cards[1:], strict=False))
        assert all(before["hint"] != after["hint"] for before, after in pairs)
        fronts = {card["prompt"]["text"] for card in cards}
        hints = {card["hint"] for card in cards}
        if support == "full":
            assert fronts == {"Don't __________."}
            assert hints == {"t… · gr…", "four words", "a gift nobody thanks for"}
        else:
            assert all(before["prompt"] != after["prompt"] for before, after in pairs)
            assert fronts == {
                "Don't take __________ __________ granted.",
                "Don't __________ it for __________.",
                "Don't take it for __________.",
            }
            assert hints == {"Two short words", "t… · gr…", "gr…", "a gift nobody thanks for"}


def test_puzzles_that_share_their_only_hint_do_not_follow_each_other(client: TestClient) -> None:
    line = {**GRANTED["sentences"][0]}
    line["easier"] = [
        easier("it", "for", hints=["Two short words"]),
        easier("take", "granted", hints=["a gift nobody thanks for"]),
        easier("granted", hints=["a gift nobody thanks for"]),
    ]
    practice = practised(client, {**GRANTED, "sentences": [line]})
    cards = [shown(practice, "easier") for _ in range(100)]
    pairs = zip(cards, cards[1:], strict=False)
    assert all(before["hint"] != after["hint"] for before, after in pairs)
    assert len({card["prompt"]["text"] for card in cards}) == 3


def test_a_hint_is_not_repeated_on_the_next_sentence_when_another_helps(client: TestClient) -> None:
    lines = [
        sentence(
            f"{who} is on the fence.",
            "on the fence",
            sentence_id=name,
            meaning=f"undecided {name}",
            hints=[GARDENS, own],
        )
        for name, who, own in (("s1", "Maya", "three words"), ("s2", "Tom", "o… / fe…"))
    ]
    practice = practised(client, {"target": "on the fence", "sentences": lines})
    cards = [shown(practice, "full") for _ in range(30)]
    pairs = list(zip(cards, cards[1:], strict=False))
    assert all(before["sentence_id"] != after["sentence_id"] for before, after in pairs)
    assert all(before["hint"] != after["hint"] for before, after in pairs)
    assert Counter(card["hint"] for card in cards)[GARDENS] > 0


def test_the_only_hint_is_shown_again(client: TestClient) -> None:
    practice = practised(client, NEITHER)
    assert [shown(practice, "full")["hint"] for _ in range(3)] == ["n… / n…"] * 3


def test_the_first_avoided_option_matters_most() -> None:
    rng = random.Random(1)
    assert {choose(rng, ["a", "b", "c"], "a", "b") for _ in range(20)} == {"c"}
    assert {choose(rng, ["a", "b"], "a", "b") for _ in range(20)} == {"b"}
    assert choose(rng, ["a"], "a") == "a"


def test_reload_restart_and_reveal_keep_the_puzzle_and_its_hint(client: TestClient) -> None:
    practice = practised(client, GRANTED)
    for _ in range(6):
        card = shown(practice, "easier")
        assert practice.card() == card
        with TestClient(create_app()) as restarted:
            again = Practice(restarted, practice.now, seed=99)
            assert again.card() == card
            revealed = again.reveal(card)
        assert (revealed["prompt"], revealed["hint"]) == (card["prompt"], card["hint"])
        assert practice.card() == revealed


def test_a_take_belongs_to_a_puzzle_and_hint_that_the_sentence_has(client: TestClient) -> None:
    practice = practised(client, NEITHER)
    easy, full = shown(practice, "easier"), shown(practice, "full")
    for card in (easy, full):
        assert upload_take(client, card, str(uuid4())).status_code == 200
        # A take saved before hints were always shown has none.
        assert upload_take(client, card, str(uuid4()), hint=None).status_code == 200
    invented = {**full["prompt"], "text": "She speaks neither __________ nor Italian."}
    assert upload_take(client, full, str(uuid4()), prompt=invented).status_code == 409


def test_a_take_cannot_claim_the_hint_of_another_puzzle(client: TestClient) -> None:
    practice = practised(client, GRANTED)
    full = shown(practice, "full")
    assert upload_take(client, full, str(uuid4()), hint="Two short words").status_code == 409


def test_a_finished_session_holds_no_puzzle(client: TestClient) -> None:
    practice = practised(client, FENCE)
    practice.rate(practice.card(), "got_it")
    assert practice.daily()["card"] is None
    with practice.database.read() as connection:
        view = load_view(connection, "en")
    assert view and (view.puzzle_index, view.hint_index) == (None, None)
