from typing import Any

import pytest

from phrase_gym.coach.card_checks import card_problems
from phrase_gym.coach.companion_checks import companion_problems, gloss_frame_problems
from phrase_gym.coach.misspelling import mentions_typo
from phrase_gym.contracts.import_contracts import Cue
from phrase_gym.contracts.languages import LearningLanguage

TYPED = "strongly believe"
GOOD_CUES = [
    {"situation": "We __________ that the plan will work. (=We truly think)", "partner_line": None},
    {"situation": "I __________ she is right. (=I am sure)", "partner_line": "Is Ana right?"},
]


def answer(kind: str = "phrase", target: str = "strongly believe", **card: Any) -> dict[str, Any]:
    return {
        "outcome": "ready",
        "reason": "",
        "kind": kind,
        "target": target,
        "card": {
            "text": "We strongly believe it works.",
            "explanation": "Target chunk: strongly believe. Say you are sure.",
            "cues": GOOD_CUES,
            "recall_hints": ["firm / bel...", "strongly / be..."],
            "usage_contexts": ["opinions"],
            "detailed_explanation": None,
            **card,
        },
    }


def test_a_well_formed_phrase_card_has_no_problems() -> None:
    assert card_problems(answer(), "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("changed", "problem"),
    [
        (answer(recall_hints=["Strongly / BELIEVE", "strong / bel..."]), "recall_hints.0"),
        (
            answer(cues=[{"situation": "We strongly believe __________.", "partner_line": None}]),
            "cues.0: the cue shows the complete target",
        ),
        (
            answer(cues=[{"situation": "We ___ that it works.", "partner_line": None}]),
            "cues.0.situation: use exactly one __________ gap",
        ),
        (
            answer(
                cues=[
                    *GOOD_CUES,
                    {"situation": "They __________ it. (=think)", "partner_line": None},
                ]
            ),
            "cues: a phrase card needs 1 to 2 cues",
        ),
        (
            answer(kind="word", target="reluctant", cues=GOOD_CUES[:1]),
            "cues: a word card needs 2 to 3 cues",
        ),
        (answer(recall_hints=["only one"]), "recall_hints: List should have at least 2 items"),
        (
            answer(recall_hints=["strongly / bel...", "strong / beli..."]),
            "recall_hints.1: “beli...” shows 4 of the 7 letters of a target word",
        ),
        (
            answer(recall_hints=["strongly / believe", "strong / bel..."]),
            "recall_hints.0: the hint gives the complete target",
        ),
        (
            answer(
                target="Would you rather we", recall_hints=["would / rather / you", "we / ra..."]
            ),
            "recall_hints.0: the hint leaves only 2 of the target's 16 letters hidden",
        ),
        (
            answer(recall_hints=["bel... / the plan", "strong / bel..."]),
            "recall_hints.0: “the plan” is already visible in a cue",
        ),
        (
            answer(
                cues=[
                    {"situation": "We __________ it. (=strongly believe)", "partner_line": None},
                ]
            ),
            "cues.0: the gloss contains the answer “strongly believe”",
        ),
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


GERMAN_CUES = [
    {"situation": "__________ ist offen. (=дверь)", "partner_line": None},
    {"situation": "Mach bitte __________ zu. (=дверь в комнату)", "partner_line": None},
]


def german(**card: Any) -> dict[str, Any]:
    fields = {
        "text": "Die Tür ist offen.",
        "explanation": "**die Tür** — дверь (женский род, мн. ч. die Türen).",
        "cues": GERMAN_CUES,
        "recall_hints": ["T... / aufmachen", "T... / klingeln"],
        "usage_contexts": ["дом"],
    }
    return answer(kind="word", target="die Tür", **(fields | card))


def test_a_german_noun_card_with_its_article_and_fragments_passes() -> None:
    assert card_problems(german(), "coach-1", "Tür", "de") == []


@pytest.mark.parametrize(
    ("hints", "problem"),
    [
        (["Tü... / aufmachen", "T... / klingeln"], "recall_hints.0: “Tü...” shows 2 of the 3"),
        (["T... / aufmachen", "T... / klingeln und"], "recall_hints.1: “klingeln und” ends"),
    ],
)
def test_german_hints_count_umlauts_and_articles(hints: list[str], problem: str) -> None:
    found = card_problems(german(recall_hints=hints), "coach-1", "Tür", "de")
    assert any(item.startswith(problem) for item in found), found


@pytest.mark.parametrize(
    ("target", "hint"),
    [
        ("Would you rather we", "would / rather"),
        ("How has your day been so far?", "been / so far"),
        ("That sounds fun!", "sounds / f..."),
        ("with a grain of salt", "a gr... / salt"),
        ("charge", "cha... / extra"),
        ("I'm on the fence", "I'm / fe..."),
    ],
)
def test_measured_hints_from_the_rules_pass(target: str, hint: str) -> None:
    hints = [hint, "zz... / other"]
    assert card_problems(answer(target=target, recall_hints=hints), "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("target", "hint"),
    [
        ("I'm on the fence", "on / fen..."),
        ("charge", "char... / extra"),
        ("charge", "ch...ge / for a service"),
        ("reach out", "reach / o..."),
        ("reluctant", "relucta / admit"),
        ("reluctant", "reluctan"),
        ("reluctant", "...luctan... / admit"),
    ],
)
def test_hints_that_give_away_short_targets_are_rejected(target: str, hint: str) -> None:
    problems = card_problems(
        answer(target=target, recall_hints=[hint, "zz... / other"]), "c-1", TYPED, "en"
    )
    assert any(problem.startswith("recall_hints.0") for problem in problems)


def short_answer(target: str, kind: str, hints: list[str], **card: Any) -> dict[str, Any]:
    cues = [
        {"situation": f"Context {index}: __________ there. (=sense {index})", "partner_line": None}
        for index in range(1, 3)
    ]
    return answer(kind=kind, target=target, cues=cues, recall_hints=hints, **card)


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
            "recall_hints.0: the hint is the target's opening words in order",
        ),
        (
            {"target": "draft", "kind": "word", "hints": ["dr... / edit a", "dr... / rough"]},
            "recall_hints.0: “edit a” ends with the bare word “a”",
        ),
        (
            {"target": "owe", "kind": "word", "hints": ["o... / money", "o... / money"]},
            "",
        ),
        (
            {"target": "owe", "kind": "word", "hints": ["o... / the bank", "ow... / the bank"]},
            "recall_hints.1: it shares “bank” with recall_hints.0",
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


def word_card(target: str, text: str, hints: list[str], cues: list[str]) -> dict[str, Any]:
    return answer(
        kind="word",
        target=target,
        text=text,
        cues=[{"situation": cue, "partner_line": None} for cue in cues],
        recall_hints=hints,
    )


RISE_CUES = [
    "Fuel costs keep __________ every month. (=getting higher)",
    "Our rent __________ by 10% last year. (=got higher)",
]


@pytest.mark.parametrize(
    ("card", "problem"),
    [
        (
            word_card(
                "rise",
                "Prices rise fast.",
                ["ri... / getting higher", "ri... / sharply"],
                RISE_CUES,
            ),
            "recall_hints.0: “getting higher” repeats a cue gloss",
        ),
        (
            word_card(
                "rise",
                "Prices rise fast.",
                ["ri... / sharply", "ri... / sharply upward"],
                RISE_CUES,
            ),
            "recall_hints.1: it shares “sharply” with recall_hints.0",
        ),
        (
            word_card(
                "rise", "Prices rise sharply.", ["ri... / prices", "ri... / sharply"], RISE_CUES
            ),
            "recall_hints: every companion comes from the example sentence",
        ),
        (
            word_card(
                "posted",
                "Keep me posted.",
                ["pos... / waiting for news", "pos... / job interview"],
                [
                    "Good luck! Keep me __________. (=updated)",
                    "Keep me __________ on the results. (=told more about)",
                ],
            ),
            "cues.1: the gloss ends with “about” before “on”",
        ),
        (
            word_card(
                "unwilling",
                "She was unwilling to help.",
                ["unw... / help", "unw... / at first"],
                [
                    "He seemed __________ to change. (=not willing to)",
                    "They were __________ partners. (=reluctant)",
                ],
            ),
            "cues.0: the gloss ends with “to” before “to”",
        ),
        (
            word_card(
                "keen",
                "She's keen to start.",
                ["ke... / to help", "ke... / on football"],
                [
                    "I'm __________ to learn. (=Eager)",
                    "Are you __________ to come? (=eager.)",
                ],
            ),
            "cues.1: it repeats the gloss of cues.0",
        ),
    ],
)
def test_companion_and_gloss_frame_rules_name_the_problem(
    card: dict[str, Any], problem: str
) -> None:
    assert any(found.startswith(problem) for found in card_problems(card, "coach-1", TYPED, "en"))


@pytest.mark.parametrize(
    ("target", "text", "hints"),
    [
        ("rise", "Prices rise sharply.", ["ri... / prices", "ri... / by itself"]),
        ("go", "Let's go.", ["g... / home", "g... / for a walk"]),
        ("fit", "These shoes fit.", ["f... / like a glove", "f... / the lock"]),
    ],
)
def test_very_short_words_can_meet_the_companion_rules(
    target: str, text: str, hints: list[str]
) -> None:
    card = word_card(
        target, text, hints, ["We __________ there. (=one)", "They __________ again. (=two)"]
    )
    assert card_problems(card, "coach-1", TYPED, "en") == []


@pytest.mark.parametrize(
    ("target", "cue"),
    [
        ("carry on", "Let's __________ with the plan. (=carry on)"),
        ("get on", "I __________ with my boss. (=get on)"),
    ],
)
def test_a_phrasal_verb_gloss_may_end_on_its_particle(target: str, cue: str) -> None:
    assert gloss_frame_problems([Cue(situation=cue, partner_line=None)]) == []


def test_an_empty_gloss_is_not_repeated_by_every_companion() -> None:
    cues = [Cue(situation="Prices __________ again. (=)", partner_line=None)]
    hints = ["ri... / sharp increase", "ri... / sea levels"]
    assert companion_problems(hints, "rise", cues, "Prices rise.", "en") == []


def test_function_words_follow_the_cards_learning_language() -> None:
    english = answer(recall_hints=["firm / bel...", "strongly / den"])
    assert card_problems(english, "coach-1", TYPED, "en") == []
    german_end = german(recall_hints=["T... / aufmachen", "T... / klingeln den"])
    found = card_problems(german_end, "coach-1", "Tür", "de")
    assert any(item.startswith("recall_hints.1: “klingeln den” ends") for item in found), found
    english_end = answer(recall_hints=["firm / bel...", "strongly / the"])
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
        (
            {"cues": [GERMAN_CUES[0], {"situation": "Not die tür: __________ zu. (=дверь)"}]},
            "cues.1.situation",
        ),
    ],
)
def test_a_card_never_quotes_the_typed_misspelling(card: dict[str, Any], path: str) -> None:
    found = card_problems(corrected("die tür", **card), "coach-1", "die tür", "de")
    assert (
        f"{path}: do not mention the typed misspelling «die tür»; show only the corrected wording"
        in found
    )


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
        "text": "Der Hund bellt.",
        "explanation": "**der Hund** — собака.",
        "cues": GERMAN_CUES,
        "recall_hints": ["H... / bellen", "H... / Leine"],
        "usage_contexts": ["Tiere"],
    }
    assert not any(
        "misspelling" in item
        for item in card_problems(capitalised(fields), "coach-1", "hund", "de")
    )
    leaked = capitalised(fields | {"usage_contexts": ["Tiere", "der hund"]})
    found = card_problems(leaked, "coach-1", "hund", "de")
    assert any(item.startswith("usage_contexts.1: do not mention") for item in found), found


def real_word_typo(**card: Any) -> dict[str, Any]:
    fields = {
        "text": "Ich weiß, dass das Haus alt ist.",
        "explanation": "**dass** — союз «что».",
        "cues": [
            {"situation": "Ich glaube, __________ er kommt. (=что)", "partner_line": None},
            {"situation": "Schön, __________ du da bist. (=что)", "partner_line": None},
        ],
        "recall_hints": ["d... / glauben", "d... / hoffen"],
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
    card = real_word_typo(text="Ich weiß, dass er kommt. Das Haus ist alt.")
    assert not any("misspelling" in item for item in card_problems(card, "coach-1", typed, "de"))
    copied = real_word_typo(text="Ich weiß, das er kommt.")
    found = card_problems(copied, "coach-1", typed, "de")
    assert any(item.startswith("text: do not mention") for item in found), found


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
