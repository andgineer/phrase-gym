"""What Coach requires of the easier puzzles and hints that a model writes."""

from typing import Any

import pytest

from phrase_gym.coach.card_checks import card_problems
from phrase_gym.contracts.languages import LearningLanguage

GARDENS = "picture sitting between two gardens"


def easy(*hidden: str, hints: list[str]) -> dict[str, Any]:
    return {"hidden": [{"text": part, "occurrence": None} for part in hidden], "hints": hints}


def problems(
    target: str,
    text: str,
    hidden: list[str],
    hints: list[str],
    *easier: dict[str, Any],
    meaning: str = "undecided",
    language: LearningLanguage = "en",
) -> list[str]:
    line = {
        "text": text,
        "hidden": [{"text": part, "occurrence": None} for part in hidden],
        "meaning": meaning,
        "situation": None,
        "partner_line": None,
        "hints": hints,
        "easier": list(easier),
    }
    card = {
        "explanation": "What to say.",
        "sentences": [line],
        "usage_contexts": ["talk"],
        "detailed_explanation": None,
    }
    answer = {"kind": "phrase", "target": target, "correction": None, "card": card}
    return card_problems(answer, "coach-1", target, language)


@pytest.mark.parametrize(
    ("target", "text", "hidden", "hints", "easier", "meaning", "language"),
    [
        (
            "der Schlüssel",
            "Wo ist der Schlüssel?",
            ["der Schlüssel"],
            ["артикль + Sch…"],
            [easy("der", "üssel", hints=["артикль + Sch…"])],
            "Где ключ?",
            "de",
        ),
        (
            "neither … nor",
            "She speaks neither French nor Italian.",
            ["neither", "nor"],
            ["n… / n…"],
            [easy("nor", hints=["n… / n…"])],
            "She doesn't speak either language",
            "en",
        ),
        (
            "on the fence",
            "I'm still on the fence about moving.",
            ["on the fence"],
            [GARDENS, "3 words · f…"],
            [easy("fence", hints=[GARDENS])],
            "Undecided",
            "en",
        ),
        (
            "take it for granted",
            "Don't take it for granted.",
            ["take it for granted"],
            ["t… · gr…"],
            [easy("it", "for", hints=["Two short words"])],
            "Remember how much it is worth",
            "en",
        ),
        (
            "suggest taking",
            "I suggest taking a break.",
            ["suggest taking"],
            ["suggest + take"],
            [easy("taking", hints=["take"])],
            "think we should have",
            "en",
        ),
        (
            "aufstehen",
            "Ich stehe um sechs auf.",
            ["stehe", "auf"],
            ["st... / auf"],
            [easy("auf", hints=["a..."])],
            "встаю",
            "de",
        ),
        (
            "aufstehen",
            "Ich muss um sieben aufstehen.",
            ["aufstehen"],
            ["auf... / Wecker"],
            [easy("stehen", hints=["ste...", "...ste... / Wecker"])],
            "вставать",
            "de",
        ),
    ],
)
def test_the_wanted_puzzles_pass(
    target: str,
    text: str,
    hidden: list[str],
    hints: list[str],
    easier: list[dict[str, Any]],
    meaning: str,
    language: LearningLanguage,
) -> None:
    assert problems(target, text, hidden, hints, *easier, meaning=meaning, language=language) == []


def fence(hints: list[str], *easier: dict[str, Any]) -> list[str]:
    text = "I'm still on the fence about moving."
    return problems("on the fence", text, ["on the fence"], hints, *easier)


@pytest.mark.parametrize(
    ("found", "problem"),
    [
        (fence([GARDENS]), "sentences.0.easier: add a puzzle that shows part"),
        (
            fence([GARDENS], easy("fence", hints=["fenc..."])),
            "sentences.0.easier.0.hints.0: “fenc...” shows 4 of the 5 letters",
        ),
        (
            fence([GARDENS], easy("fence", hints=["still / f..."])),
            "sentences.0.easier.0.hints.0: “still” is already visible",
        ),
        (
            fence([GARDENS], easy("fence", hints=["the fence"])),
            "sentences.0: Value error, easier.0: hints cannot repeat the complete hidden wording",
        ),
        (
            fence(["f... / ___ about it"], easy("fence", hints=[GARDENS])),
            "sentences.0: Value error, hints cannot contain a gap",
        ),
        (
            problems(
                "aufstehen",
                "Ich muss um sieben aufstehen.",
                ["aufstehen"],
                ["steh... / Wecker"],
                easy("stehen", hints=["...eh... / Wecker"]),
                meaning="вставать",
                language="de",
            ),
            "sentences.0.hints.0: “steh...” does not fit “aufstehen”",
        ),
        (
            problems(
                "aufstehen",
                "Ich muss um sieben aufstehen.",
                ["aufstehen"],
                ["auf... / Wecker"],
                easy("stehen", hints=["stehe..."]),
                meaning="вставать",
                language="de",
            ),
            "sentences.0.easier.0.hints.0: “stehe...” shows 5 of the 6 letters",
        ),
        (
            problems(
                "take it for granted",
                "Don't take it for granted.",
                ["take it for granted"],
                ["take / granted"],
                easy("granted", hints=["gr..."]),
                meaning="forget its worth",
            ),
            "sentences.0.hints.0: the hint hands over 11 of the target's 16 letters",
        ),
    ],
)
def test_puzzle_problems_name_their_place(found: list[str], problem: str) -> None:
    assert any(item.startswith(problem) for item in found), found


def test_a_one_letter_answer_needs_no_easier_puzzle() -> None:
    assert not any("easier" in item for item in problems("I", "Here I am.", ["I"], ["me, myself"]))
