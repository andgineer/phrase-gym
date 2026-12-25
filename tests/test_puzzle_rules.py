"""What an authored easier puzzle and its hints may show."""

from typing import Any

import pytest
from pydantic import ValidationError

from phrase_gym.contracts.import_contracts import ImportSentence, spans_of
from phrase_gym.contracts.sentence_gaps import masked

KEY = "Wo ist der Schlüssel?"
NEITHER = "She speaks neither French nor Italian."
FENCE = "I'm still on the fence about moving."
GRANTED = "Don't take it for granted."


def parts(*wording: str | dict[str, Any]) -> list[dict[str, Any]]:
    return [{"text": part} if isinstance(part, str) else part for part in wording]


def built(text: str, full: list[str], hints: list[str], *easier: dict[str, Any]) -> ImportSentence:
    return ImportSentence.model_validate(
        {
            "sentence_id": "s1",
            "text": text,
            "hidden": parts(*full),
            "meaning": "the sense",
            "hints": hints,
            "easier": list(easier),
        }
    )


def easy(*wording: str | dict[str, Any], hint: str = "a fair clue") -> dict[str, Any]:
    return {"hidden": parts(*wording), "hints": [hint]}


def fronts(sentence: ImportSentence) -> list[str]:
    hidden = [sentence.hidden, *(puzzle.hidden for puzzle in sentence.easier)]
    return [masked(sentence.text, spans_of(sentence.text, one)) for one in hidden]


@pytest.mark.parametrize(
    ("text", "full", "hint", "easier", "shown"),
    [
        (
            KEY,
            ["der Schlüssel"],
            "артикль + Sch…",
            [easy("der", "üssel", hint="артикль + Sch…")],
            ["Wo ist __________?", "Wo ist ___ Schl_____?"],
        ),
        (
            NEITHER,
            ["neither", "nor"],
            "n… / n…",
            [easy("nor", hint="n… / n…"), easy("neither", hint="n… / n…")],
            [
                "She speaks __________ French __________ Italian.",
                "She speaks neither French __________ Italian.",
                "She speaks __________ French nor Italian.",
            ],
        ),
        (
            FENCE,
            ["on the fence"],
            "picture sitting between two gardens",
            [easy("fence", hint="picture sitting between two gardens")],
            ["I'm still __________ about moving.", "I'm still on the __________ about moving."],
        ),
        (
            GRANTED,
            ["take it for granted"],
            "t… · g…",
            [easy("it", "for", hint="Two short words")],
            ["Don't __________.", "Don't take __________ __________ granted."],
        ),
        (
            "I suggest taking a break.",
            ["suggest taking"],
            "suggest + take",
            [easy("taking", hint="suggest + take")],
            ["I __________ a break.", "I suggest __________ a break."],
        ),
    ],
)
def test_every_puzzle_comes_from_the_same_spoken_sentence(
    text: str, full: list[str], hint: str, easier: list[dict[str, Any]], shown: list[str]
) -> None:
    sentence = built(text, full, [hint], *easier)
    assert fronts(sentence) == shown
    for puzzle in [sentence, *sentence.easier]:
        pieces, position = [], 0
        for start, end in spans_of(text, puzzle.hidden):
            pieces += [text[position:start], text[start:end]]
            position = end
        assert "".join([*pieces, text[position:]]) == text


def test_letters_that_also_stand_as_a_word_can_be_named_inside_another() -> None:
    inside = {"text": "in", "inside_word": True}
    sentence = built("Keep it in mind.", ["in mind"], ["remember"], easy(inside))
    assert fronts(sentence)[1] == "Keep it in m__d."


@pytest.mark.parametrize(
    ("easier", "message"),
    [
        ([easy("neither", "nor")], "must leave part of the hidden wording visible"),
        ([easy("French")], "can hide only wording that full recall hides"),
        ([easy("neither French")], "can hide only wording that full recall hides"),
        ([easy("either")], None),
        ([easy("nor"), easy("nor", hint="another clue")], "repeats an earlier one"),
        ([easy("ni")], "does not occur in"),
        ([easy("nor", hint="nor")], "cannot repeat the complete hidden wording"),
        ([easy("either", hint="n + either")], "cannot repeat the complete hidden wording"),
        ([easy("either", hint="neither one")], "cannot repeat the complete hidden wording"),
        ([easy("nor", hint="n__")], "cannot contain a gap"),
        ([{"hidden": parts("nor"), "hints": []}], "at least 1 item"),
        ([{"hidden": [], "hints": ["n…"]}], "at least 1 item"),
        ([easy(part) for part in ("n", "o", "r", "ne", "ei")], "at most 4 items"),
    ],
)
def test_an_easier_puzzle_hides_less_and_never_gives_the_answer(
    easier: list[dict[str, Any]], message: str | None
) -> None:
    if message is None:
        built(NEITHER, ["neither", "nor"], ["n… / n…"], *easier)
        return
    with pytest.raises(ValidationError, match=message):
        built(NEITHER, ["neither", "nor"], ["n… / n…"], *easier)


@pytest.mark.parametrize(
    "hint", ["neither / nor", "nor / neither", "NEITHER … NOR", "say nor after neither"]
)
def test_a_hint_never_lists_the_whole_answer_in_any_order(hint: str) -> None:
    with pytest.raises(ValidationError, match="cannot repeat the complete hidden wording"):
        built(NEITHER, ["neither", "nor"], [hint])
