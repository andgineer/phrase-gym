"""The easier puzzle asks for less than full recall, in the words of each language."""

from http import HTTPStatus
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.phrase_packages import (
    coach_card,
    coach_references,
    lesson,
    make_package,
    phrase,
    references,
    sentence,
    submit_coach,
)
from tests.puzzle_sentences import FENCE, GRANTED, KEY, built, easy, shown


@pytest.mark.parametrize(
    ("text", "full", "hint", "easier", "problem"),
    [
        (
            "Let's play it by ear.",
            "play it by ear",
            "pl… / ear",
            easy("ear", hint="no sheet music"),
            "already gives “ear”",
        ),
        (
            "I enjoy cooking.",
            "enjoy cooking",
            "enjoy + cook",
            easy("enjoy", hint="e…"),
            "already gives “enjoy”",
        ),
        (
            "Ich möchte Wasser trinken.",
            "trinken",
            "tri…",
            easy("inken", hint="Durst"),
            "hides more letters than full recall",
        ),
        (
            "Kannst du die Tür zumachen?",
            "zumachen",
            "zum…",
            easy("chen", hint="Es zieht"),
            "hides nearly as many letters as full recall",
        ),
        ("Kannst du die Tür zumachen?", "zumachen", "zu…", easy("chen", hint="Es zieht"), None),
        ("That is only fair.", "fair", "f…", easy("ir", hint="like a good referee"), None),
        ("I enjoy cooking.", "enjoy cooking", "enjoy + cook", easy("ing", hint="not “to”"), None),
        (
            GRANTED,
            "take it for granted",
            "a gift nobody thanks for",
            easy("it", "for", hint="two short words"),
            None,
        ),
        (FENCE, "on the fence", "o… t… f…", easy("fence", hint="between two gardens"), None),
        (KEY, "der Schlüssel", "артикль + Sch…", easy("der", "üssel", hint="от двери"), None),
    ],
)
def test_the_easier_puzzle_asks_for_less_than_the_full_hint_leaves(
    text: str, full: str, hint: str, easier: dict[str, Any], problem: str | None
) -> None:
    found = shown(built(text, [full], [hint], easier), "de" if "Wasser" in text else "en")
    assert found == "" if problem is None else problem in found


def test_a_language_without_a_word_list_goes_by_length() -> None:
    line = ("Vidimo se sutra kod kuće.", ["Vidimo se sutra"], ["a clue"])
    short = built(*line, easy("se"), partner_line="Kako se zoveš?")
    assert shown(short, "sr") == ""
    long = built(*line, easy("sutra"), partner_line="Radiš li sutra?")
    assert "the visible partner line shows the hidden wording “sutra”" in shown(long, "sr")


ICE = sentence(
    "Let's break the ice first.",
    "break the ice",
    partner_line="Is there ice on the road?",
    easier=[easy("ice", hint="frozen water")],
)


def test_an_import_names_the_card_whose_front_shows_its_answer(client: TestClient) -> None:
    package = make_package(lessons=[lesson("a", "A", [phrase(1), phrase(2, sentences=[ICE])])])
    body = {"package": package, "references": references(package)}
    refused = client.post("/api/imports", json=body)
    assert refused.status_code == 422
    assert (
        "lessons.0.phrases.1.sentences.0: easier.0: the visible partner line shows the hidden "
        "wording “ice”" in refused.json()["detail"][0]["msg"]
    )
    # The corrected batch goes in whole, under the same identities and without duplicates.
    package["lessons"][0]["phrases"][1]["sentences"][0]["partner_line"] = "Nobody is talking."
    assert client.post("/api/imports", json=body).json()["added_count"] == 2
    assert client.post("/api/imports", json=body).json()["added_count"] == 2
    found = client.get("/api/phrases", params={"language": "en"}).json()["items"]
    assert len(found) == 2


@pytest.mark.parametrize(
    ("partner_line", "status"), [("Ice again?", 409), ("Quiet, isn't it?", 200)]
)
def test_a_coach_card_is_judged_with_the_same_rules(
    client: TestClient, partner_line: str, status: int
) -> None:
    request_id = submit_coach(client, "break the ice").json()["request_id"]
    line = ICE | {"partner_line": partner_line}
    body = {
        "result_id": request_id,
        "phrase": coach_card(request_id, target="break the ice", sentences=[line]),
        "references": coach_references("s1"),
    }
    response = client.post(f"/api/imports/{request_id}/result", json=body)
    assert response.status_code == status, response.text
    if status == HTTPStatus.CONFLICT:
        assert "sentences.0: easier.0: the visible partner line shows" in response.json()["detail"]


@pytest.mark.parametrize(
    ("text", "hidden", "hint", "meaning", "partner_line", "problem"),
    [
        (
            "You can have either tea or coffee.",
            ["either", "or"],
            "e… / o…",
            "choose either one or the other",
            None,
            "the visible meaning shows the hidden wording “either … or”",
        ),
        (
            "It was so cold that we left.",
            ["so", "that"],
            "s… / t…",
            "It was so bad that we went home",
            "So you say that you left?",
            "the visible meaning shows the hidden wording “so … that”",
        ),
        (
            "It was so cold that we left.",
            ["so", "that"],
            "s… / t…",
            "We left because of the cold",
            "So you say that you left?",
            None,
        ),
        (
            "She sings both well and loudly.",
            ["both", "and"],
            "b… / a…",
            "both of these things and not only one",
            None,
            "the visible meaning shows the hidden wording “both … and”",
        ),
    ],
)
def test_a_meaning_never_shows_a_whole_pair_of_small_words(  # noqa: PLR0913
    text: str,
    hidden: list[str],
    hint: str,
    meaning: str,
    partner_line: str | None,
    problem: str | None,
) -> None:
    puzzle = easy(hidden[0], hint="first half")
    card = built(text, hidden, [hint], puzzle, meaning=meaning, partner_line=partner_line)
    assert shown(card, "en") == (problem or "")
