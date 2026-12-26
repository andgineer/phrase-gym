"""Every example hint in the card instructions passes the checks that judge real cards."""

import re
from typing import Any

import pytest

from phrase_gym.coach.card_checks import card_problems
from phrase_gym.coach.prompt_text import resource

Level = tuple[list[str], str]

RULES = resource("content-rules.md")
GERMAN_RULES = resource("content-rules-de.md")


def problems(  # noqa: PLR0913
    target: str,
    text: str,
    full: Level,
    easier: list[Level],
    meaning: str,
    language: str = "en",
) -> list[str]:
    def parts(hidden: list[str]) -> list[dict[str, Any]]:
        return [{"text": part, "occurrence": None} for part in hidden]

    sentence = {
        "text": text,
        "hidden": parts(full[0]),
        "meaning": meaning,
        "situation": None,
        "partner_line": None,
        "hints": [full[1]],
        "easier": [{"hidden": parts(hidden), "hints": [hint]} for hidden, hint in easier],
    }
    card = {
        "explanation": "x",
        "sentences": [sentence],
        "usage_contexts": ["x"],
        "detailed_explanation": None,
    }
    answer = {"outcome": "ready", "reason": "", "target": target, "correction": None, "card": card}
    return card_problems(answer, "coach-1", target, language)


# The table shows the easier fronts; the full sentence, gaps and meaning complete each card.
TABLE = {
    "on the fence": (
        "I'm still on the fence about moving.",
        ["on the fence"],
        [["fence"]],
        "undecided",
    ),
    "take it for granted": (
        "We take it for granted.",
        ["take it for granted"],
        [["granted"]],
        "we don't value it enough",
    ),
    "reluctant": ("He was reluctant to admit it.", ["reluctant"], [["tant"]], "not willing"),
    "neither … nor": (
        "She speaks neither French nor Italian.",
        ["neither", "nor"],
        [["nor"]],
        "She doesn't speak either language",
    ),
    "suggest taking": (
        "I suggest taking a short break.",
        ["suggest taking"],
        [["suggest"], ["taking"]],
        "I think we should have",
    ),
    "So far, so good.": (
        "So far, so good.",
        ["So far, so good"],
        [["good"]],
        "everything has gone well until now",
    ),
}


def table_rows() -> dict[str, list[list[str]]]:
    rows: dict[str, list[list[str]]] = {}
    target = ""
    table = RULES.split("| Its hint |\n")[1].split("\n\n")[0].splitlines()[1:]
    for line in table:
        name, *cells = [cell.strip().strip("`") for cell in line.strip("|").split("|")]
        target = name or target
        rows.setdefault(target, []).append(cells)
    return rows


@pytest.mark.parametrize("target", TABLE)
def test_the_table_of_two_levels_passes_the_checks(target: str) -> None:
    text, hidden, easier, meaning = TABLE[target]
    rows = table_rows()[target]
    assert set(TABLE) == set(table_rows())
    for (_, front, _), parts in zip(rows, easier, strict=True):
        shown = text
        for part in parts:
            shown = shown.replace(part, "___")
        assert re.sub("_+", "___", front) == shown
    levels = [(parts, row[2]) for row, parts in zip(rows, easier, strict=True)]
    assert problems(target, text, (hidden, rows[0][0]), levels, meaning) == []


@pytest.mark.parametrize(
    ("hint", "target", "text", "meaning", "easier"),
    [
        (
            "w… a gr… o… s…",
            "with a grain of salt",
            "Take that with a grain of salt.",
            "without believing all of it",
            (["grain"], "a tiny piece"),
        ),
        (
            "H… h… y… · 7 words",
            "Have you ever been to Japan before?",
            "Have you ever been to Japan before?",
            "is this your first time there",
            (["ever been"], "at any time"),
        ),
        (
            "as a mule",
            "stubborn",
            "My uncle is so stubborn.",
            "never changes his mind",
            (["born"], "as a mule"),
        ),
    ],
)
def test_the_hints_named_in_the_text_pass_the_checks(
    hint: str, target: str, text: str, meaning: str, easier: Level
) -> None:
    assert f"`{hint}`" in RULES
    hidden = text.rstrip("?.") if text == target else target
    assert problems(target, text, ([hidden], hint), [easier], meaning) == []


@pytest.mark.parametrize(
    ("target", "text", "full", "easier", "meaning"),
    [
        (
            "der Schlüssel",
            "Wo ist der Schlüssel?",
            (["der Schlüssel"], "опред. артикль + Sch…"),
            (["der", "üssel"], "опред. артикль м. р."),
            "ключ",
        ),
        (
            "die Tür",
            "Ich warte an der Tür.",
            (["der Tür"], "дат. п.: опред. артикль + T…"),
            (["der", "ür"], "опред. артикль ж. р. в дат. п."),
            "у двери",
        ),
        (
            "einkaufen",
            "Ich kaufe heute ein.",
            (["kaufe", "ein"], "k… / e…"),
            (["kaufe"], "в магазине"),
            "делаю покупки",
        ),
        (
            "einkaufen",
            "Ich muss heute noch einkaufen.",
            (["einkaufen"], "e…"),
            (["aufen"], "в магазине"),
            "сделать покупки",
        ),
    ],
)
def test_the_german_examples_pass_the_checks(
    target: str, text: str, full: Level, easier: Level, meaning: str
) -> None:
    for hint in (full[1], easier[1]):
        assert f"`{hint}`" in GERMAN_RULES
    assert problems(target, text, full, [easier], meaning, "de") == []


def test_a_source_noun_after_ein_hides_the_noun_alone() -> None:
    easier = (["üssel"], "для двери")
    found = problems(
        "der Schlüssel",
        "Ich habe einen Schlüssel.",
        (["Schlüssel"], "Sch…"),
        [easier],
        "ключ",
        "de",
    )
    assert found == []


@pytest.mark.parametrize(
    ("target", "text", "verb", "form", "base"),
    [
        ("avoid talking", "Please avoid talking during the film.", "avoid", "talking", "talk"),
        ("I look forward to hearing from you.",) * 2 + ("forward", "hearing", "hear"),
    ],
)
def test_an_ing_form_can_be_hidden_whole_or_by_its_ending(
    target: str, text: str, verb: str, form: str, base: str
) -> None:
    full = [text.rstrip(".")] if target == text else [target]
    first = "I l… f… t…" if target == text else "a…"
    whole = (full, f"{first} + {base}")
    meaning = "choose not to do it"
    for hint in (base, f"not “to {base}”"):
        assert problems(target, text, whole, [([form], hint)], meaning) == []
        assert problems(target, text, whole, [(["ing"], f"not “to {base}”")], meaning) == []
    assert problems(target, text, whole, [([verb], "polite")], meaning) == []
