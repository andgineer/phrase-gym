import pytest

from phrase_gym.contracts.sentence_gaps import described, hidden_spans, hidden_wording, masked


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
        ("An article on art.", [("art", 2)], "An ___icle on art."),
        ("So far, so good.", [("So far, so good", None)], "__________."),
        ("reach out", [("ea", None), ("ut", None)], "r__ch o__"),
        ("I'm on it.", [("I'm", None)], "__________ on it."),
    ],
)
def test_gaps_are_derived_from_the_text(
    text: str, parts: list[tuple[str, int | None]], shown: str
) -> None:
    spans = hidden_spans(text, parts)
    assert masked(text, spans) == shown
    assert hidden_wording(text, spans) == " ".join(part for part, _ in parts)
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
        ("neither one nor two", [("nor", None), ("neither", None)], "must come after"),
        ("by five at the latest", [("at the", None), ("the latest", None)], "must come after"),
        ("Ready by __________.", [("Ready", None)], "without a gap"),
    ],
)
def test_parts_that_do_not_describe_a_gap_are_refused(
    text: str, parts: list[tuple[str, int | None]], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        hidden_spans(text, parts)
