"""What an authored easier puzzle and its hints may show."""

from typing import Any

import pytest
from pydantic import ValidationError

from phrase_gym.contracts.sentence_contracts import ImportSentence, spans_of
from phrase_gym.contracts.sentence_gaps import masked
from tests.puzzle_sentences import FENCE, GRANTED, KEY, built, easy, parts, shown

NEITHER = "She speaks neither French nor Italian."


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


@pytest.mark.parametrize(
    ("text", "full", "easier", "beside", "place"),
    [
        (FENCE, ["on the fence"], [], {"meaning": "on the fence"}, "meaning"),
        (
            FENCE,
            ["on the fence"],
            [],
            {"partner_line": "Still on the FENCE about moving?"},
            "partner line",
        ),
        (FENCE, ["on the fence"], [], {"situation": "Sitting on the fence"}, "situation"),
        (
            FENCE,
            ["on the fence"],
            ["fence"],
            {"partner_line": "Which side of the fence are you on?"},
            "partner line",
        ),
        (
            "I suggest taking a break.",
            ["suggest taking"],
            ["taking"],
            {"partner_line": "Did you suggest taking a break?"},
            "partner line",
        ),
        (
            KEY,
            ["der Schlüssel"],
            ["der", "üssel"],
            {"situation": "Schlüssel verloren"},
            "situation",
        ),
        (
            NEITHER,
            ["neither", "nor"],
            [],
            {"partner_line": "Neither tea nor coffee?"},
            "partner line",
        ),
        (
            GRANTED,
            ["take it for granted"],
            ["take", "granted"],
            {"partner_line": "I take my health for granted."},
            "partner line",
        ),
        ("I go home.", ["go"], [], {"partner_line": "Do you go now?"}, "partner line"),
        (
            "Let's break the ice first.",
            ["break the ice"],
            ["ice"],
            {"partner_line": "Is there ice on the road?"},
            "partner line",
        ),
        (
            "It cost an arm and a leg.",
            ["an arm and a leg"],
            ["arm"],
            {"situation": "talking about a broken arm"},
            "situation",
        ),
        ("I took a nap.", ["took a nap"], ["nap"], {"meaning": "had a nap"}, "meaning"),
    ],
)
def test_nothing_beside_the_gap_shows_the_answer(
    text: str, full: list[str], easier: list[str], beside: dict[str, str], place: str
) -> None:
    puzzles = [easy(*easier)] if easier else []
    sentence = built(text, full, ["a clue"], *puzzles, **beside)
    language = "de" if text == KEY else "en"
    assert f"the visible {place} shows the hidden wording" in shown(sentence, language)


def test_the_answer_elsewhere_in_the_sentence_is_refused() -> None:
    twice = "On the fence? Yes, still on the fence."
    second = [{"text": "on the fence"}]
    sentence = built(twice, second, ["a clue"])
    assert "the visible sentence shows the hidden wording" in shown(sentence, "en")


@pytest.mark.parametrize(
    ("text", "full", "easier", "beside"),
    [
        (
            GRANTED,
            ["take it for granted"],
            ["it", "for"],
            {"partner_line": "Thanks for the help, I need it.", "situation": "Is it good for you?"},
        ),
        (GRANTED, ["take it for granted"], ["for"], {"partner_line": "Thanks for coming."}),
        (NEITHER, ["neither", "nor"], ["nor"], {"situation": "nor any other"}),
        (NEITHER, ["neither", "nor"], ["nor"], {"meaning": "She doesn't speak either language"}),
        (NEITHER, ["neither", "nor"], [], {"partner_line": "Does neither of them help?"}),
        (KEY, ["der Schlüssel"], ["der", "üssel"], {"situation": "in der Küche"}),
        ("The article is about art.", ["art"], [], {"partner_line": "Which article?"}),
        (
            GRANTED,
            ["take it for granted"],
            ["take", "it"],
            {"partner_line": "I take tea, it helps."},
        ),
        ("Play with me.", ["Play with"], ["with"], {"partner_line": "Come with us."}),
        ("I've been to Rome.", ["been to"], ["been"], {"partner_line": "Have you been well?"}),
        (
            "It was so cold that we left.",
            ["so", "that"],
            [],
            {"partner_line": "So you say that you left?"},
        ),
    ],
)
def test_common_words_and_other_words_beside_the_gap_are_fine(
    text: str, full: list[str], easier: list[str], beside: dict[str, str]
) -> None:
    sentence = built(text, full, ["a clue"], *([easy(*easier)] if easier else []), **beside)
    assert shown(sentence, "de" if text == KEY else "en") == ""


@pytest.mark.parametrize(
    ("text", "full", "hint", "easier"),
    [
        (KEY, ["der Schlüssel"], "Schlüssel", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "der + üs…sel", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "Schl…üssel", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "Schlüsse…", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "üsse…", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "der Schlüsse…", []),
        (KEY, ["der Schlüssel"], "Schlüsse…", []),
        (KEY, ["der Schlüssel"], "der / Schl… / …üssel", []),
        ("Ich will aufstehen.", ["aufstehen"], "auf…stehen", []),
        ("Ich will aufstehen.", ["aufstehen"], "auf…stehe…", []),
        ("Ich will aufstehen.", ["aufstehen"], "stehen", ["stehen"]),
        ("Ich will aufstehen.", ["aufstehen"], "stehe…", ["stehen"]),
        ("I enjoy cooking.", ["enjoy cooking"], "enjoy + cook", ["enjoy", "ook"]),
        ("Please reach out to me.", ["reach out"], "reach / ou…", []),
        ("I enjoy cooking.", ["enjoy cooking"], "enjoy + cook + ing", []),
        ("I enjoy cooking.", ["enjoy cooking"], "enjoy + cook + -ing", []),
        ("I enjoy cooking.", ["enjoy cooking"], "enjoy + cook + …ing", []),
        ("I suggest taking it.", ["suggest taking"], "suggest + take + ing", []),
        ("I enjoy cooking.", ["enjoy cooking"], "enjoy + cook-ing", []),
        ("I enjoy cooking.", ["enjoy cooking"], "cook + ing", ["cooking"]),
        (FENCE, ["on the fence"], "fen-ce", ["fence"]),
        (FENCE, ["on the fence"], "fen / ce", ["fence"]),
        (KEY, ["der Schlüssel"], "Schlüs-sel", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "der Schlüs-sel", []),
    ],
)
def test_a_hint_never_finishes_a_word_or_nearly_the_whole_answer(
    text: str, full: list[str], hint: str, easier: list[str]
) -> None:
    puzzles = [easy(*easier, hint=hint)] if easier else []
    with pytest.raises(ValidationError, match="hints cannot"):
        built(text, full, ["a clue"] if easier else [hint], *puzzles)


@pytest.mark.parametrize(
    ("text", "full", "hint", "easier"),
    [
        (KEY, ["der Schlüssel"], "Sch… / Tür", ["der", "üssel"]),
        (KEY, ["der Schlüssel"], "der / Sch…", []),
        ("Ich will aufstehen.", ["aufstehen"], "ste… / um sieben", ["stehen"]),
        ("Ich will aufstehen.", ["aufstehen"], "auf… / Wecker", []),
        (
            "I look forward to meeting you.",
            ["look forward to meeting"],
            "look forward to + meet",
            [],
        ),
        ("I suggest understanding it.", ["suggest understanding"], "suggest + understand", []),
        (NEITHER, ["neither", "nor"], "nei… / n…", []),
        ("She owes me.", ["owes"], "o… / money", []),
        ("We strongly believe it.", ["strongly believe"], "strong / bel…", []),
        ("I enjoy cooking.", ["enjoy cooking"], "e… + cook", []),
        ("Come as soon as you can.", ["as soon as"], "a… s… a…", []),
    ],
)
def test_a_hint_that_leaves_real_work_is_kept(
    text: str, full: list[str], hint: str, easier: list[str]
) -> None:
    puzzles = [easy(*easier, hint=hint)] if easier else []
    built(text, full, ["a clue"] if easier else [hint], *puzzles)


@pytest.mark.parametrize(
    ("text", "full", "hint", "starts"),
    [
        (KEY, "der Schlüssel", "Sch… / Tür", "der"),
        (FENCE, "on the fence", "fe… / garden", "on"),
        ("You'll get the hang of it.", "get the hang of", "ha… / practice", "get"),
        (KEY, "der Schlüssel", "артикль + Sch…", None),
        (KEY, "der Schlüssel", "d… Sch…", None),
        (FENCE, "on the fence", "o… t… f…", None),
        ("Ich will aufstehen.", "aufstehen", "…steh… / Wecker", None),
    ],
)
def test_opening_letters_begin_with_the_first_hidden_word(
    text: str, full: str, hint: str, starts: str | None
) -> None:
    if starts is None:
        built(text, [full], [hint])
        return
    with pytest.raises(ValidationError, match=f"start at “{starts}”, the first hidden word"):
        built(text, [full], [hint])


@pytest.mark.parametrize("full", ["suggest + understand", "sug…"])
def test_the_base_verb_may_stand_beside_the_easier_gap(full: str) -> None:
    line = ("I suggest understanding it.", ["suggest understanding"])
    built(*line, [full], easy("understanding", hint="understand"))
    with pytest.raises(ValidationError, match="hints cannot complete “understanding”"):
        built(*line, [full], easy("understanding", hint="understandi…"))


def test_an_easier_part_is_looked_for_inside_the_hidden_wording_only() -> None:
    film = ("Please avoid talking during the film.", ["avoid talking"], ["a… + talk"])
    assert built(*film, easy("ing", hint="not “to talk”")).puzzles()[1][1] == [(17, 20)]
    twice = ("Keep singing during the film.", ["singing"], ["si…"])
    with pytest.raises(ValidationError, match="give its occurrence"):
        built(*twice, easy("ing", hint="not “to sing”"))
    chosen = {"hidden": [{"text": "ing", "occurrence": 2}], "hints": ["la la la"]}
    assert built(*twice, chosen).puzzles()[1][1] == [(9, 12)]


@pytest.mark.parametrize(
    ("text", "hidden", "hint", "easier"),
    [
        ("J'ai besoin d'un café.", "besoin d'", "b… d'", easy("besoin", hint="be…")),
        ("J'ai besoin d’un café.", "besoin d’", "b… d’", easy("besoin", hint="be…")),
        ("Je suis d'accord avec toi.", "d'accord", "d'…", easy("accord", hint="oui")),
    ],
)
def test_an_elided_word_stands_whole_in_a_hint(
    text: str, hidden: str, hint: str, easier: dict[str, Any]
) -> None:
    built(text, [hidden], [hint], easier)
    with pytest.raises(ValidationError, match="hints cannot repeat the complete hidden wording"):
        built(text, [hidden], [hidden], easier)
