import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach.hint_checks import contains_words, letters
from phrase_gym.contracts.search_terms import query_terms, search_key
from tests.phrase_packages import Package, lesson, make_package, phrase, publish, sentence

WATER, LEAF = "पानी", "पान"
COMPOSED, DECOMPOSED = "caf\u00e9", "cafe\u0301"


def test_a_combining_mark_belongs_to_its_word() -> None:
    assert search_key(f"मुझे {WATER} चाहिए।") == f" मुझे {WATER} चाहिए "
    assert search_key(WATER) != search_key(LEAF)
    assert query_terms(f"{WATER} {LEAF} {WATER}") == [WATER, LEAF]
    # An emoji's variation selector is a mark without a letter, so it is no word.
    assert search_key("I \u2764\ufe0f tea") == " i tea "


@pytest.mark.parametrize(
    ("one", "other"),
    [
        (COMPOSED, DECOMPOSED),
        (COMPOSED.upper(), DECOMPOSED),
        ("Schlu\u0308ssel", "schl\u00fcssel"),
        ("Straße", "STRASSE"),
        ("Tiếng Việt", "Tie\u0302\u0301ng Vie\u0323\u0302t"),
    ],
)
def test_encodings_and_cases_of_one_spelling_share_a_key(one: str, other: str) -> None:
    assert search_key(one) == search_key(other)
    assert query_terms(one) == query_terms(other)


def test_an_accent_still_distinguishes_words() -> None:
    assert search_key(COMPOSED) != search_key("cafe")


def test_coach_compares_words_by_the_same_spelling() -> None:
    assert contains_words(f"Un {DECOMPOSED} noir", [COMPOSED])
    assert not contains_words(f"मुझे {WATER} चाहिए।", [LEAF])
    assert letters(WATER) != letters(LEAF)
    assert letters(f"{DECOMPOSED}, 2_") == COMPOSED


def one_item(text: str, hidden: str, *hints: str) -> Package:
    line = sentence(text, hidden, hints=list(hints))
    title = f"Au {DECOMPOSED}"
    return make_package(lessons=[lesson("l", title, [phrase(1, target=hidden, sentences=[line])])])


def test_search_finds_an_accented_word_however_it_is_typed(client: TestClient) -> None:
    publish(client, one_item(f"Un {DECOMPOSED} noir.", DECOMPOSED, "c…"))
    for query in (COMPOSED, DECOMPOSED, COMPOSED.upper()):
        params = {"language": "en", "query": query}
        assert len(client.get("/api/phrases", params=params).json()["items"]) == 1
        assert len(client.get("/api/lessons", params=params).json()["items"]) == 1


def test_a_hint_is_refused_only_for_the_answer_itself(client: TestClient) -> None:
    publish(client, one_item(f"मुझे {WATER} चाहिए।", WATER, LEAF))
    repeated = one_item(f"Un {DECOMPOSED} noir.", DECOMPOSED, COMPOSED)
    response = client.post("/api/imports", json={"package": repeated, "references": {}})
    assert response.status_code == 422
    assert "hints cannot repeat" in response.text
