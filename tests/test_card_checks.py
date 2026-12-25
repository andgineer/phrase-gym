from typing import Any

import pytest

from phrase_gym.coach.card_checks import card_problems
from phrase_gym.coach.companion_checks import companion_problems, meaning_problems
from phrase_gym.coach.hint_checks import HintAnswer
from phrase_gym.coach.misspelling import mentions_typo
from phrase_gym.contracts.import_contracts import ImportSentence
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_gaps import described

TYPED = "strongly believe"


def easier_puzzle(text: str, hidden: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hides only the last word of the wording, or the end of a single word."""
    wording = hidden[-1]["text"]
    start, end = text.find(wording), text.find(wording) + len(wording)
    if start < 0 or (len(hidden) == 1 and len(wording) < 2):
        return []
    if len(hidden) == 1:
        start = text.rfind(" ", start, end) + 1 if " " in wording else (start + end + 1) // 2
    part = described(text, (start, end))._asdict()
    return [{"hidden": [part], "hints": ["final piece"]}]


def line(text: str, hidden: str, meaning: str, /, *hints: str, **changes: Any) -> dict[str, Any]:
    built = {
        "text": text,
        "hidden": [{"text": hidden, "occurrence": None}],
        "meaning": meaning,
        "situation": None,
        "partner_line": None,
        "hints": list(hints),
        **changes,
    }
    return {"easier": easier_puzzle(built["text"], built["hidden"]), **built}


HINTS = ("firm / bel...", "strongly / be...")


def believe(*hints: str, **changes: Any) -> dict[str, Any]:
    text = "We strongly believe that the plan will work."
    return line(text, TYPED, "truly think", *(hints or HINTS), **changes)


ANA = line(
    "I strongly believe she is right.", TYPED, "am sure", "stro... / fact", partner_line="Is it so?"
)


def answer(kind: str = "phrase", target: str = "strongly believe", **card: Any) -> dict[str, Any]:
    return {
        "outcome": "ready",
        "reason": "",
        "kind": kind,
        "target": target,
        "card": {
            "explanation": "Target chunk: strongly believe. Say you are sure.",
            "sentences": [believe(), ANA],
            "usage_contexts": ["opinions"],
            "detailed_explanation": None,
            **card,
        },
    }


def hinted(*hints: str) -> dict[str, Any]:
    return answer(sentences=[believe(*hints)])


def test_a_well_formed_phrase_card_has_no_problems() -> None:
    assert card_problems(answer(), "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("changed", "problem"),
    [
        (hinted("Strongly / BELIEVE", "strong / bel..."), "sentences.0: Value error, hints cannot"),
        (
            answer(sentences=[believe(partner_line="Do you strongly believe it?")]),
            "sentences.0: Value error, the visible partner line shows the hidden wording",
        ),
        (
            answer(
                sentences=[
                    believe("firm / bel...", hidden=[{"text": "strongly", "occurrence": None}])
                ]
            ),
            "sentences.0.hidden: hide the whole target and nothing else",
        ),
        (
            answer(
                sentences=[
                    believe(
                        hidden=[{"text": "strongly believe that", "occurrence": None}],
                    ),
                ],
            ),
            "sentences.0.hidden: hide the whole target and nothing else",
        ),
        (
            answer(sentences=[believe(hidden=[{"text": "firmly believe", "occurrence": None}])]),
            "sentences.0: Value error, hidden part “firmly believe” does not occur",
        ),
        (
            answer(sentences=[believe(text="We __________ strongly believe that it works.")]),
            "sentences.0: Value error, text must be the complete spoken sentence",
        ),
        (
            answer(
                sentences=[believe(), ANA, line("They strongly believe it.", TYPED, "think", "f")]
            ),
            "sentences: a phrase card needs 1 to 2 sentences",
        ),
        (
            answer(kind="word", target="strongly believe", sentences=[ANA]),
            "sentences: a word card needs 2 to 3 sentences",
        ),
        (answer(sentences=[believe(hints=[])]), "sentences.0.hints: List should have at least 1"),
        (
            hinted("strongly / bel...", "firm / beli..."),
            "sentences.0.hints.1: “beli...” shows 4 of the 7 letters of a target word",
        ),
        (
            hinted("we strongly / believe", "strong / bel..."),
            "sentences.0: Value error, hints cannot repeat the complete hidden wording",
        ),
        (
            answer(
                target="come up with",
                sentences=[line("She came up with it.", "came up with", "had", "come up with")],
            ),
            "sentences.0.hints.0: the hint gives the complete target",
        ),
        (
            answer(
                target="Would you rather we",
                sentences=[
                    line(
                        "Would you rather we left?",
                        "Would you rather we",
                        "Would you prefer us to",
                        "would / rather / you",
                    )
                ],
            ),
            "sentences.0.hints.0: the hint leaves only 2 of the target's 16 letters hidden",
        ),
        (
            hinted("bel... / the plan", "firm / bel..."),
            "sentences.0.hints.0: “the plan” is already visible on the card",
        ),
        (
            answer(sentences=[believe(meaning="strongly believe")]),
            "sentences.0: Value error, the visible meaning shows the hidden wording",
        ),
        (answer(sentences=None), "sentences: List should have at least 1 item"),
        (
            answer(accepted_variants=["firmly believe"]),
            "accepted_variants: Extra inputs are not permitted",
        ),
        (answer(target=""), "target: missing"),
        ({**answer(), "card": None}, "card: missing"),
        (answer(unexpected="field"), "unexpected: Extra inputs are not permitted"),
    ],
)
def test_structural_problems_are_named(changed: dict[str, Any], problem: str) -> None:
    assert any(
        found.startswith(problem) for found in card_problems(changed, "coach-1", TYPED, "en")
    )


DOOR_HINTS = ("T... / aufmachen", "T... / klingeln")
CLOSE_DOOR = line("Mach bitte die Tür zu.", "die Tür", "дверь в комнату", "T... / leise")


def door(*hints: str, **changes: Any) -> dict[str, Any]:
    return line("Die Tür ist offen.", "Die Tür", "дверь", *(hints or DOOR_HINTS), **changes)


def german(**card: Any) -> dict[str, Any]:
    fields = {
        "explanation": "**die Tür** — дверь (женский род, мн. ч. die Türen).",
        "sentences": [door(), CLOSE_DOOR],
        "usage_contexts": ["дом"],
    }
    return answer(kind="word", target="die Tür", **(fields | card))


def test_a_german_noun_card_with_its_article_and_fragments_passes() -> None:
    assert card_problems(german(), "coach-1", "Tür", "de") == []


@pytest.mark.parametrize(
    ("hints", "problem"),
    [
        (["Tü... / aufmachen", "T... / klingeln"], "sentences.0.hints.0: “Tü...” shows 2 of the 3"),
        (["T... / aufmachen", "T... / klingeln und"], "sentences.0.hints.1: “klingeln und” ends"),
    ],
)
def test_german_hints_count_umlauts_and_articles(hints: list[str], problem: str) -> None:
    found = card_problems(german(sentences=[door(*hints), CLOSE_DOOR]), "coach-1", "Tür", "de")
    assert any(item.startswith(problem) for item in found), found


@pytest.mark.parametrize(
    ("target", "hint"),
    [
        ("Would you rather we", "wo... / rather"),
        ("This would allow you to", "wo... / allow"),
        ("neither … nor", "n… / n…"),
        ("suggest taking", "suggest + take"),
        ("on the fence", "picture sitting between two gardens"),
        ("on the fence", "3 words · f…"),
        ("How has your day been so far?", "been / so far"),
        ("That sounds fun!", "sounds / f..."),
        ("with a grain of salt", "a gr... / salt"),
        ("charge", "cha... / extra"),
        ("I'm on the fence", "I'm / fe..."),
    ],
)
def test_measured_hints_from_the_rules_pass(target: str, hint: str) -> None:
    card = short_answer(target, "phrase", [hint, "zz... / other"])
    assert card_problems(card, "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("target", "hint"),
    [
        ("I'm on the fence", "on / fen..."),
        ("Would you rather we", "would / rather"),
        ("take it for granted", "take / granted"),
        ("get the hang of", "hang / of"),
        ("charge", "char... / extra"),
        ("charge", "ch...ge / for a service"),
        ("reach out", "reach / o..."),
        ("reluctant", "relucta / admit"),
        ("reluctant", "reluctan"),
        ("reluctant", "...luctan... / admit"),
    ],
)
def test_hints_that_give_away_short_targets_are_rejected(target: str, hint: str) -> None:
    card = short_answer(target, "phrase", [hint, "zz... / other"])
    problems = card_problems(card, "c-1", TYPED, "en")
    named = ("sentences.0.hints.0", "sentences.0: Value error, hints cannot")
    assert any(problem.startswith(named) for problem in problems), problems


def short_answer(target: str, kind: str, hints: list[str], **card: Any) -> dict[str, Any]:
    sentences = [
        line(f"Context {index}: {target} there.", target, f"sense {index}", *hints)
        for index in range(1, 3)
    ]
    return answer(kind=kind, target=target, sentences=sentences, **card)


@pytest.mark.parametrize(
    ("target", "kind", "hints"),
    [
        ("go", "word", ["g... / home", "g... / for a walk"]),
        ("owe", "word", ["o... / the bank", "o... / a favour"]),
        ("lend", "word", ["le... / me your pen", "le... / a hand"]),
        ("touch base", "phrase", ["touch / next week", "base / short call"]),
        ("reach out", "phrase", ["re... / to someone", "re... / with questions"]),
        ("It's up to you", "phrase", ["up to / choose", "up / either way"]),
    ],
)
def test_short_targets_can_still_meet_every_hint_rule(
    target: str, kind: str, hints: list[str]
) -> None:
    assert card_problems(short_answer(target, kind, hints), "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        (
            {
                "target": "It's up to you",
                "kind": "phrase",
                "hints": ["it's / up", "up to / choose"],
            },
            "sentences.0.hints.0: the hint is the target's opening words in order",
        ),
        (
            {"target": "draft", "kind": "word", "hints": ["dr... / edit a", "dr... / rough"]},
            "sentences.0.hints.0: “edit a” ends with the bare word “a”",
        ),
        (
            {"target": "owe", "kind": "word", "hints": ["o... / money", "o... / money"]},
            "",
        ),
        (
            {"target": "owe", "kind": "word", "hints": ["o... / the bank", "ow... / the bank"]},
            "sentences.0.hints.1: it shares “bank” with sentences.0.hints.0",
        ),
    ],
)
def test_hint_set_rules_name_the_problem(changes: dict[str, Any], problem: str) -> None:
    extra = {key: value for key, value in changes.items() if key not in {"target", "kind", "hints"}}
    found = card_problems(
        short_answer(changes["target"], changes["kind"], changes["hints"], **extra),
        "coach-1",
        TYPED,
        "en",
    )
    assert found and any(item.startswith(problem) for item in found)


def test_bold_parts_of_the_target_are_not_treated_as_contrasts() -> None:
    card = short_answer(
        "It's up to you",
        "phrase",
        ["up to / choose", "you / either way"],
        explanation="**It's up to you** means you decide; **up to** marks whose choice it is.",
    )
    assert card_problems(card, "coach-1", TYPED, "en") == []


@pytest.mark.parametrize("help_field", ["explanation", "detailed_explanation"])
@pytest.mark.parametrize(
    ("target", "kind", "hints", "language", "help_text"),
    [
        (
            "Mach dir keine Sorgen",
            "phrase",
            ["keine Sor... / um mich", "Sor... / alles gut"],
            "de",
            "**Mach dir keine Sorgen** — не волнуйся. О ком-то говорят с **um**.",
        ),
        (
            "reach out",
            "phrase",
            ["re... / to someone", "re... / with questions"],
            "en",
            "**reach out** means contact someone; use **to** before the person.",
        ),
        (
            "lend",
            "word",
            ["le... / a hand", "le... / me your pen"],
            "en",
            "**lend** means give temporarily; **a hand** makes it an offer to help.",
        ),
    ],
)
def test_bold_grammar_and_support_terms_are_not_inferred_to_be_competing_expressions(
    help_field: str,
    target: str,
    kind: str,
    hints: list[str],
    language: LearningLanguage,
    help_text: str,
) -> None:
    card = short_answer(target, kind, hints, **{help_field: help_text})
    assert card_problems(card, "coach-1", target, language) == []


@pytest.mark.parametrize(
    ("target", "hint"),
    [
        ("pitch", "make a pi... / investors"),
        ("pitch", "a pi... / sales"),
        ("fence", "the fe... / garden"),
    ],
)
def test_function_words_that_introduce_the_target_are_not_dangling(target: str, hint: str) -> None:
    card = short_answer(target, "word", [hint, "zz... / other"])
    assert card_problems(card, "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("target", "hint"), [("pitch", "pi... / edit a"), ("draft", "dr... / edit a")]
)
def test_a_hint_that_really_ends_on_an_article_still_fails(target: str, hint: str) -> None:
    problems = card_problems(
        short_answer(target, "word", [hint, "zz... / other"]), "coach-1", TYPED, "en"
    )
    assert any("ends with the bare word “a”" in problem for problem in problems)


def word_card(target: str, *sentences: dict[str, Any]) -> dict[str, Any]:
    return answer(kind="word", target=target, sentences=list(sentences))


RENT = line("Our rent rose by 10% last year.", "rose", "got higher", "ro... / suddenly")


@pytest.mark.parametrize(
    ("card", "problem"),
    [
        (
            word_card(
                "rise",
                line(
                    "Fuel costs rise every month.",
                    "rise",
                    "keep getting higher",
                    "ri... / getting higher",
                ),
                RENT,
            ),
            "sentences.0.hints.0: “getting higher” repeats the meaning",
        ),
        (
            word_card(
                "rise",
                RENT,
                line(
                    "Fuel costs rise every month.",
                    "rise",
                    "go up",
                    "ri... / sharply",
                    "ri... / sharply upward",
                ),
            ),
            "sentences.1.hints.1: it shares “sharply” with sentences.1.hints.0",
        ),
        (
            word_card(
                "posted",
                line("Good luck! Keep me posted.", "posted", "updated", "pos... / waiting"),
                line(
                    "Keep me posted on the results.",
                    "posted",
                    "told more about",
                    "pos... / job interview",
                ),
            ),
            "sentences.1.meaning: it ends with “about” before “on”",
        ),
        (
            word_card(
                "unwilling",
                line(
                    "He seemed unwilling to change.",
                    "unwilling",
                    "not willing to",
                    "unw... / at first",
                ),
                line("They were unwilling partners.", "unwilling", "reluctant", "unw... / forced"),
            ),
            "sentences.0.meaning: it ends with “to” before “to”",
        ),
        (
            word_card(
                "keen",
                line("I'm keen to learn.", "keen", "Eager", "ke... / on football"),
                line("Are you keen to come?", "keen", "eager.", "ke... / on football"),
            ),
            "sentences.1.meaning: it repeats the meaning of sentences.0",
        ),
    ],
)
def test_companion_and_meaning_rules_name_the_problem(card: dict[str, Any], problem: str) -> None:
    assert any(found.startswith(problem) for found in card_problems(card, "coach-1", TYPED, "en"))


@pytest.mark.parametrize(
    ("target", "hints"),
    [
        ("rise", ["ri... / prices", "ri... / by itself"]),
        ("go", ["g... / home", "g... / for a walk"]),
        ("fit", ["f... / like a glove", "f... / the lock"]),
    ],
)
def test_very_short_words_can_meet_the_companion_rules(target: str, hints: list[str]) -> None:
    assert card_problems(short_answer(target, "word", hints), "coach-1", TYPED, "en") == []


def test_an_inflected_or_split_target_is_left_to_the_reviewer() -> None:
    split = line(
        "She speaks neither French nor Italian.",
        "neither",
        "not one and not the other",
        "nei... / languages",
        hidden=[{"text": "neither", "occurrence": None}, {"text": "nor", "occurrence": None}],
    )
    assert card_problems(answer(target="neither … nor", sentences=[split]), "c", TYPED, "en") == []
    inflected = line("She came up with it.", "came up with", "invented", "c... / idea")
    card = answer(target="come up with", sentences=[inflected])
    assert card_problems(card, "coach-1", TYPED, "en") == []


def parsed(sentence: dict[str, Any]) -> ImportSentence:
    return ImportSentence.model_validate({**sentence, "sentence_id": "s1"})


@pytest.mark.parametrize(
    ("target", "text", "meaning"),
    [
        ("carry on", "Let's carry on with the plan.", "go on"),
        ("get on", "I get on with my boss.", "am friendly, on"),
    ],
)
def test_a_phrasal_verb_meaning_may_end_on_its_particle(
    target: str, text: str, meaning: str
) -> None:
    assert meaning_problems("s", parsed(line(text, target, meaning, "x... / y")), target) == []


def test_the_word_after_the_last_gap_decides_the_meaning_frame() -> None:
    sentence = line(
        "Pick the kids up from school.",
        "Pick",
        "collect from",
        "p... / car",
        hidden=[{"text": "Pick", "occurrence": None}, {"text": "up", "occurrence": None}],
    )
    problems = meaning_problems("s", parsed(sentence), "pick up")
    assert problems and "“from” before “from”" in problems[0]


def test_a_wordless_meaning_is_not_repeated_by_every_companion() -> None:
    sentence = line(
        "Prices rise again.", "rise", "…", "ri... / sharp increase", "ri... / sea levels"
    )
    hints = sentence["hints"]
    assert companion_problems("s", sentence["meaning"], hints, HintAnswer("rise", "en")) == []


def test_function_words_follow_the_cards_learning_language() -> None:
    english = hinted("firm / bel...", "strongly / den")
    assert card_problems(english, "coach-1", TYPED, "en") == []
    german_end = german(sentences=[door("T... / aufmachen", "T... / klingeln den"), CLOSE_DOOR])
    found = card_problems(german_end, "coach-1", "Tür", "de")
    assert any("hints.1: “klingeln den” ends" in item for item in found), found
    english_end = hinted("firm / bel...", "strongly / the")
    assert any(
        "ends with the bare word" in item for item in card_problems(english_end, "c-1", TYPED, "en")
    )
    assert not any("ends with" in item for item in card_problems(english_end, "c-1", TYPED, "de"))


@pytest.mark.parametrize(
    ("correction", "problem"),
    [
        (None, None),
        ({"original": "strongly beleive", "corrected": "strongly believe"}, None),
        ({"original": "beleive", "corrected": "believe"}, None),
        ({"original": "strongly believe", "corrected": "strongly believe"}, "must differ"),
        ({"original": "stongly", "corrected": "strongly"}, "copied exactly from the input"),
        ({"original": "beleive", "corrected": "belief"}, "the target or whole words of it"),
        ({"original": "beleive", "corrected": "believ"}, "the target or whole words of it"),
        ({"original": "e", "corrected": "believe"}, "whole words copied exactly from the input"),
        ({"original": "beleive"}, "give the original and corrected wording"),
    ],
)
def test_a_correction_names_the_typed_span_and_the_target(
    correction: dict[str, str] | None, problem: str | None
) -> None:
    found = card_problems(
        {**answer(), "correction": correction}, "coach-1", "strongly beleive", "en"
    )
    corrections = [item for item in found if item.startswith("correction")]
    assert corrections == [] if problem is None else any(problem in item for item in corrections)


def corrected(original: str, **card: Any) -> dict[str, Any]:
    return {**german(**card), "correction": {"original": original, "corrected": "die Tür"}}


@pytest.mark.parametrize(
    ("card", "path"),
    [
        ({"explanation": "**die Tür** — дверь. Исправлено, было: «die tür»."}, "explanation"),
        ({"detailed_explanation": "Не путайте с «die tür»."}, "detailed_explanation"),
        ({"usage_contexts": ["дом", "die tür"]}, "usage_contexts.1"),
    ],
)
def test_a_card_never_quotes_the_typed_misspelling(card: dict[str, Any], path: str) -> None:
    found = card_problems(corrected("die tür", **card), "coach-1", "die tür", "de")
    assert (
        f"{path}: do not mention the typed misspelling «die tür»; show only the corrected wording"
        in found
    )


def test_a_misspelling_is_found_beside_a_sentence() -> None:
    sentences = [door(), {**CLOSE_DOOR, "situation": "Not die Tüür"}]
    [problem] = card_problems(
        corrected("die Tüür", sentences=sentences), "coach-1", "die Tüür", "de"
    )
    assert problem.startswith("sentences.1.situation: do not mention the typed misspelling")


def test_a_capitalisation_fix_still_allows_the_corrected_wording() -> None:
    assert card_problems(corrected("die tür"), "coach-1", "die tür", "de") == []


def test_a_capitalised_leak_of_a_misspelling_is_found() -> None:
    card = {**answer(), "correction": {"original": "stongly", "corrected": "strongly"}}
    card["card"]["explanation"] = "Stongly is a misspelling of strongly believe."
    found = card_problems(card, "coach-1", "stongly believe", "en")
    assert any(item.startswith("explanation: do not mention") for item in found), found


def capitalised(card: dict[str, Any]) -> dict[str, Any]:
    return {
        **answer(kind="word", target="Hund", **card),
        "correction": {"original": "hund", "corrected": "Hund"},
    }


def test_a_case_only_fix_flags_only_the_lowercase_form() -> None:
    fields = {
        "explanation": "**der Hund** — собака.",
        "sentences": [
            line("Der Hund bellt.", "Hund", "собака", "H... / Leine"),
            line("Mein Hund schläft.", "Hund", "пёс", "H... / Korb"),
        ],
        "usage_contexts": ["Tiere"],
    }
    assert not any(
        "misspelling" in item
        for item in card_problems(capitalised(fields), "coach-1", "hund", "de")
    )
    leaked = capitalised(fields | {"usage_contexts": ["Tiere", "der hund"]})
    found = card_problems(leaked, "coach-1", "hund", "de")
    assert any(item.startswith("usage_contexts.1: do not mention") for item in found), found


def house(text: str = "Ich weiß, dass das Haus alt ist.", hidden: str = "dass") -> dict[str, Any]:
    return line(text, hidden, "то, что", "d... / glauben")


def real_word_typo(**card: Any) -> dict[str, Any]:
    fields = {
        "explanation": "**dass** — союз «что».",
        "sentences": [house(), line("Schön, dass du da bist.", "dass", "что", "d... / hoffen")],
        "usage_contexts": ["придаточные"],
    }
    return {
        **answer(kind="word", target="dass", **(fields | card)),
        "correction": {"original": "das", "corrected": "dass"},
    }


def test_a_real_word_typo_allows_its_correct_uses_but_not_a_quoted_mention() -> None:
    assert not any(
        "misspelling" in item for item in card_problems(real_word_typo(), "coach-1", "das", "de")
    )
    quoted = real_word_typo(explanation="**dass** — союз «что», не путайте с «das».")
    found = card_problems(quoted, "coach-1", "das", "de")
    assert any(item.startswith("explanation: do not mention") for item in found), found
    bold = real_word_typo(detailed_explanation="**dass** und **das** klingen gleich.")
    found = card_problems(bold, "coach-1", "das", "de")
    assert any(item.startswith("detailed_explanation: do not mention") for item in found), found


@pytest.mark.parametrize(
    ("typed", "original", "corrected", "language", "text"),
    [
        ("your — I think your right.", "your", "you're", "en", "I think your right."),
        ("das — Ich weiß, das er kommt.", "das", "dass", "de", "Ich weiß, das er kommt."),
        ("Ich weiß, das er kommt.", "das", "dass", "de", "Sie sagt: Das er kommt, ist klar."),
    ],
)
def test_a_real_word_typo_copied_with_its_typed_neighbour_is_found(
    typed: str, original: str, corrected: str, language: LearningLanguage, text: str
) -> None:
    assert mentions_typo(text, original, corrected, language, typed)


def test_a_real_word_typo_away_from_its_typed_neighbours_is_a_correct_use() -> None:
    typed = "das — Ich weiß, das er kommt."
    assert not mentions_typo("Das Haus ist alt.", "das", "dass", "de", typed)
    card = real_word_typo(sentences=[house("Ich weiß, dass er kommt. Das Haus ist alt.")])
    assert not any("misspelling" in item for item in card_problems(card, "coach-1", typed, "de"))
    copied = real_word_typo(sentences=[house("Ich weiß, das er kommt.", "das")])
    found = card_problems(copied, "coach-1", typed, "de")
    assert any(item.startswith("sentences.0.text: do not mention") for item in found), found


@pytest.mark.parametrize(
    "text",
    [
        "Not 'your' here.",
        "Not ‘your’ here.",
        "Nicht ‚your‘ hier.",
        "Pas ‹your› ici.",
        "Not *your* here.",
        "Not **your** here.",
        "Not «your» here.",
    ],
)
def test_every_quote_style_marks_a_mention_of_a_real_word_typo(text: str) -> None:
    assert mentions_typo(text, "your", "you're", "en")
    assert not mentions_typo("It's your turn, isn't it?", "your", "you're", "en")
