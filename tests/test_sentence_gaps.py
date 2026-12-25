from typing import Any

import pytest

from phrase_gym.contracts.sentence_gaps import (
    Part,
    described,
    hidden_spans,
    hidden_wording,
    masked,
)

ACCENT = "\u0301"
UMLAUT = "\u0308"


@pytest.mark.parametrize(
    ("text", "parts", "shown"),
    [
        ("Ready by five at the latest.", [("at the latest", None)], "Ready by five __________."),
        (
            "She speaks neither French nor Italian.",
            [("neither", None), ("nor", None)],
            "She speaks __________ French __________ Italian.",
        ),
        ("The cat saw the dog.", [("the", None)], "The cat saw __________ dog."),
        ("Bye bye bye.", [("bye", 2)], "Bye bye __________."),
        # A whole word is meant before the same letters inside another word.
        ("Theatre is an art.", [("art", None)], "Theatre is an __________."),
        ("The article is about art.", [("art", 1)], "The article is about __________."),
        ("An article on art.", [("art", None, True)], "An ___icle on art."),
        ("keep in mind", [("in", None), ("in", None, True)], "keep __ m__d"),
        ("Someone relies on it, so go on.", [("on", 2)], "Someone relies on it, so go __________."),
        ("Banana.", [("an", 2)], "Ban__a."),
        ("So far, so good.", [("So far, so good", None)], "__________."),
        ("reach out", [("ea", None), ("ut", None)], "r__ch o__"),
        ("I'm on it.", [("I'm", None)], "__________ on it."),
        # Letters written with separate accents are still one word and one letter each.
        (f"Un cafe{ACCENT} noir.", [(f"cafe{ACCENT}", None)], "Un __________ noir."),
        (f"cafe, cafe{ACCENT}", [("cafe", None)], f"__________, cafe{ACCENT}"),
        (f"Tu{UMLAUT}r", [(f"u{UMLAUT}", None)], "T_r"),
        ("मुझे पानी चाहिए।", [("पानी", None)], "मुझे __________ चाहिए।"),
        ("पानी और पान", [("पान", None)], "पानी और __________"),
    ],
)
def test_gaps_are_derived_from_the_text(
    text: str, parts: list[tuple[Any, ...]], shown: str
) -> None:
    spans = hidden_spans(text, [Part(*part) for part in parts])
    assert masked(text, spans) == shown
    assert hidden_wording(text, spans) == " ".join(part[0] for part in parts)
    named = [described(text, span) for span in spans]
    assert hidden_spans(text, named) == spans


@pytest.mark.parametrize(
    ("text", "parts", "message"),
    [
        ("Ready by five.", [("noon", None)], "does not occur"),
        ("Ready by five.", [("ready", None)], "does not occur"),
        ("Ready by five.", [], "at least one hidden part"),
        ("Ready by five.", [(".", None)], "has no word to recall"),
        ("Bye bye bye.", [("bye", None)], "give its occurrence"),
        ("Bye bye bye.", [("bye", 3)], "has no occurrence 3"),
        # A number never moves on from whole words to the same letters inside another word.
        ("Someone relies on it.", [("on", 2)], "whole word 1 time.* no occurrence 2"),
        ("The article is about art.", [("art", 2)], "whole word 1 time.* no occurrence 2"),
        ("We rely on it.", [("on", None, True)], "inside a longer word 0 time"),
        (f"Un cafe{ACCENT} noir.", [("cafe", None)], "separates a letter from its accent"),
        (f"Die Tu{UMLAUT}r ist zu.", [("Tu", None)], "separates a letter from its accent"),
        (f"Die Tu{UMLAUT}r ist zu.", [(f"{UMLAUT}r", None)], "separates a letter from its accent"),
        ("मुझे पानी चाहिए।", [("पान", None)], "separates a letter from its accent"),
        ("neither one nor two", [("nor", None), ("neither", None)], "must come after"),
        ("by five at the latest", [("at the", None), ("the latest", None)], "must come after"),
        ("Ready by __________.", [("Ready", None)], "without a gap"),
    ],
)
def test_parts_that_do_not_describe_a_gap_are_refused(
    text: str, parts: list[tuple[Any, ...]], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        hidden_spans(text, [Part(*part) for part in parts])
