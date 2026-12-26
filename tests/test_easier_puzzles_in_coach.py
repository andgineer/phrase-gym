"""What Coach requires of the easier puzzles and hints that a model writes."""

from typing import Any

import pytest

from phrase_gym.coach.card_checks import card_problems, valid_sentences
from phrase_gym.coach.card_fronts import card_fronts
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_contracts import ImportSentence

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
    answer = {"target": target, "correction": None, "card": card}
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
            [GARDENS, "o… t… f…"],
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
            [easy("taking", hints=["take", "suggest + take"])],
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
        (
            "enjoy cooking",
            "I enjoy cooking at home.",
            ["enjoy cooking"],
            ["enjoy + cook", "enjoy + cook / spices"],
            [easy("cooking", hints=["cook", "base verb: cook"])],
            "like to make food",
            "en",
        ),
        (
            "suggest going",
            "I suggest going by train.",
            ["suggest going"],
            ["suggest + go"],
            [easy("going", hints=["go / station"]), easy("ing", hints=["not “to go”"])],
            "think we should travel",
            "en",
        ),
        (
            "look forward to meeting",
            "I look forward to meeting your team.",
            ["look forward to meeting"],
            ["l… f… t… + meet"],
            [easy("meeting", hints=["meet"]), easy("forward", hints=["for... / ahead"])],
            "will be happy to see",
            "en",
        ),
        (
            "mind opening",
            "Would you mind opening the window?",
            ["mind opening"],
            ["mind + open"],
            [easy("opening", hints=["open"])],
            "be kind enough to let air in through",
            "en",
        ),
        (
            "suggest planning",
            "I suggest planning ahead.",
            ["suggest planning"],
            ["suggest + plan"],
            [easy("planning", hints=["plan"])],
            "think we should prepare",
            "en",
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
            fence([GARDENS], easy("fence", hints=["fen..."])),
            "sentences.0.easier.0.hints.0: “fen...” shows 3 of the 5 letters",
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
                easy("stehen", hints=["steh..."]),
                meaning="вставать",
                language="de",
            ),
            "sentences.0.easier.0.hints.0: “steh...” shows 4 of the 6 letters",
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


@pytest.mark.parametrize(
    ("target", "text", "hints", "easier", "language"),
    [
        ("aufstehen", "Ich will aufstehen.", ["auf... + ...steh..."], [], "de"),
        ("der Schlüssel", "Wo ist der Schlüssel?", ["der + Schlüsse"], [], "de"),
        ("der Schlüssel", "Wo ist der Schlüssel?", ["Schlüsse…"], [], "de"),
        ("cooking", "Italian cooking is great.", ["cook + kitchen"], [], "en"),
        ("enjoy cooking", "I enjoy cooking at home.", ["enjoy / cook"], [], "en"),
        ("enjoy cooking", "I enjoy cooking at home.", ["enjoy + cook..."], [], "en"),
        ("enjoy cooking", "I enjoy cooking at home.", ["enjoy + cooki"], [], "en"),
        ("in the morning", "See you in the morning.", ["in the + morn"], [], "en"),
    ],
)
def test_only_a_stated_base_verb_escapes_the_letter_limits(
    target: str,
    text: str,
    hints: list[str],
    easier: list[dict[str, Any]],
    language: LearningLanguage,
) -> None:
    found = problems(target, text, [target], hints, *easier, language=language)
    assert any("letters" in item or "hints cannot" in item for item in found), found


def test_every_problem_of_a_sentence_is_named_at_once() -> None:
    [found] = problems(
        "on the fence",
        "I'm still on the fence about moving.",
        ["on the fence"],
        ["on the fenc…"],
        easy("fence", hints=["the fence"]),
    )
    assert "hints cannot complete “fence”: “on the fenc…”" in found
    assert "easier.0: hints cannot repeat the complete hidden wording: “the fence”" in found


def draft(*sentences: tuple[str, list[str]]) -> dict[str, Any]:
    lines = [
        {
            "text": text,
            "hidden": [{"text": "on the fence", "occurrence": None}],
            "meaning": f"undecided {index}",
            "situation": None,
            "partner_line": None,
            "hints": hints,
            "easier": [easy("fence", hints=[GARDENS])],
        }
        for index, (text, hints) in enumerate(sentences)
    ]
    card = {
        "explanation": "**on the fence** means undecided.",
        "sentences": lines,
        "usage_contexts": ["talk"],
        "detailed_explanation": None,
    }
    return {"target": "on the fence", "correction": None, "card": card}


def test_a_refused_sentence_does_not_hide_what_the_others_need() -> None:
    answer = draft(
        ("I'm still on the fence about moving.", ["on the fence"]),
        ("She's on the fence about the job.", ["sitting / the job"]),
    )
    answer["correction"] = {"original": "fense", "corrected": "wall"}
    found = card_problems(answer, "coach-1", "on the fense", "en")
    assert any(
        item.startswith("sentences.0: Value error, hints cannot repeat") for item in found
    ), found
    assert any(
        item.startswith("sentences.1.hints.0: “job” is already visible") for item in found
    ), found
    assert any(item.startswith("correction: the corrected wording must be") for item in found)


def test_a_front_shows_what_the_learner_sees_and_keeps_its_answer_apart() -> None:
    answer = draft(
        ("I'm still on the fence about moving.", ["o… t… f…", GARDENS]),
        ("She's on the fence about the job.", ["on the fence"]),
    )
    fronts = card_fronts(valid_sentences(answer))
    whole = "Line: I'm still __________ about moving.\nMeaning: undecided 0\nHint: "
    part = "Line: I'm still on the __________ about moving.\nMeaning: undecided 0\nHint: "
    assert [(front.place, front.easier, front.shown, front.answer) for front in fronts] == [
        ("sentences.0.hints.0", False, f"{whole}o… t… f…", "on the fence"),
        ("sentences.0.hints.1", False, f"{whole}{GARDENS}", "on the fence"),
        ("sentences.0.easier.0.hints.0", True, f"{part}{GARDENS}", "fence"),
    ]


def test_a_partly_shown_word_is_answered_whole_or_by_its_missing_letters() -> None:
    text = "I'm reluctant."
    sentence = {
        "sentence_id": "s1",
        "text": text,
        "hidden": [{"text": "reluctant"}],
        "meaning": "not willing",
        "hints": ["re…"],
        "easier": [{"hidden": [{"text": "tant"}], "hints": ["dragging your feet"]}],
    }
    [_, front] = card_fronts({0: ImportSentence.model_validate(sentence)})
    assert front.accepts("Reluctant.") and front.accepts("tant")
    assert not front.accepts("reluctantly")


def test_a_one_letter_answer_needs_no_easier_puzzle() -> None:
    assert not any("easier" in item for item in problems("I", "Here I am.", ["I"], ["me, myself"]))
