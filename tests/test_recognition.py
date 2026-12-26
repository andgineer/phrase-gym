import pytest

from phrase_gym.coach.basic_card import basic_card, confirmed_card, gapped, partial_form
from phrase_gym.coach.messages import message
from phrase_gym.coach.preparation_cli import PreparationError
from phrase_gym.coach.recognition import recognition_problem, recognized_card
from phrase_gym.contracts.coach_contracts import BasicCard, CoachWork
from phrase_gym.contracts.sentence_gaps import Span, masked


def shown(text: str, spans: list[Span] | None) -> str | None:
    return masked(text, spans) if spans else None


def front(card: BasicCard) -> str:
    return masked(card.text, card.spans())


def work(text: str, native_language: str = "en") -> CoachWork:
    return CoachWork(
        package_id="coach-test",
        text=text,
        learning_language="en",
        native_language=native_language,
        translation=False,
    )


@pytest.mark.parametrize(
    ("target", "partial"),
    [
        ("colour", "c____r"),
        ("their", "t___r"),
        ("reluctant", "rel____nt"),
        ("definitely", "def_____ly"),
        ("on the fence", "o_ t__ f___e"),
        ("come up with", "c__e u_ w__h"),
        ("strongly believe", "st____ly be___ve"),
        ("take it for granted", "t__e i_ f__ gr___ed"),
        ("a lot", "_ l__"),
        ("don't mind", "d__'t m__d"),
        ("misunderstanding", "mis___________ng"),
        ("responsibilities", "res___________es"),
        ("straightforward", "str__________rd"),
        ("I", None),
    ],
)
def test_a_partial_form_keeps_every_word_in_order_without_showing_any(
    target: str, partial: str | None
) -> None:
    assert shown(target, partial_form(target)) == partial


@pytest.mark.parametrize(
    ("source", "target", "cue"),
    [
        ("We strongly believe this will work", "strongly believe", "We __________ this will work"),
        ("Yes, I believe so.", "believe", "Yes, I __________ so."),
        ("I believe and believe again.", "believe", None),
        ("She came up with a plan.", "come up with", None),
        ("We believed it.", "believe", None),
        ("We think so.", "believe", None),
        (None, "believe", None),
    ],
)
def test_a_gap_replaces_exactly_one_whole_target_span(
    source: str | None, target: str, cue: str | None
) -> None:
    assert shown(source or "", gapped(source, target)) == cue


@pytest.mark.parametrize(
    ("span", "cue"),
    [
        ("came up with", "She __________ a brilliant plan overnight."),
        ("come up with", None),
        ("came", None),
        ("up with a", None),
        ("a brilliant plan", None),
        ("", None),
    ],
)
def test_the_span_realizing_the_target_is_gapped_even_when_inflected(
    span: str, cue: str | None
) -> None:
    source = "She came up with a brilliant plan overnight."
    assert shown(source, gapped(source, "come up with", span)) == cue


def test_a_span_found_twice_falls_back_to_the_literal_target() -> None:
    source = "She came up with it, then came up with more."
    assert gapped(source, "come up with", "came up with") is None
    leaky = "She came up with a plan to come up with more."
    assert gapped(leaky, "come up with", "came up with") is None
    assert gapped("We believe it, we believe.", "believe", "believe") is None
    literal = gapped("Yes, I believe so.", "believe", "believed")
    assert shown("Yes, I believe so.", literal) == "Yes, I __________ so."


def test_a_target_that_is_its_whole_source_gets_a_partial_form() -> None:
    assert gapped("Wie geht's?", "Wie geht's?", "Wie geht's?") is None
    card = basic_card("Wie geht's?", "Wie geht's?", "Wie geht's?", "ru", "Wie geht's?")
    assert card and (card.text, front(card)) == ("Wie geht's?", "W__ g___'s?")
    assert card.instruction == "Произнесите слово или фразу целиком."


def test_a_gap_is_refused_while_another_form_of_the_target_stays_visible() -> None:
    source = "She came up with a plan, and he comes up with another."
    assert gapped(source, "come up with", "came up with") is None


@pytest.mark.parametrize("target", ["misunderstanding", "responsibilities", "straightforward"])
def test_a_long_word_gets_a_partial_form_card(target: str) -> None:
    card = basic_card(target, target, None, "en")
    assert card and card.text == target and target[:3] in front(card)


def test_letters_inside_a_word_are_hidden_beside_the_same_whole_word() -> None:
    card = basic_card("keep in mind", "keep in mind", None, "en")
    assert card and front(card) == "k__p i_ m__d"
    assert front(BasicCard.model_validate_json(card.model_dump_json())) == "k__p i_ m__d"


@pytest.mark.parametrize(
    ("target", "partial"),
    [("Tu\u0308r", "T_r"), ("cafe\u0301 noir", "c__e\u0301 n__r"), ("पानी", "पा_")],
)
def test_a_partial_form_keeps_an_accent_with_its_letter(target: str, partial: str) -> None:
    card = basic_card(target, target, None, "en")
    assert card and front(card) == partial


def test_a_target_inside_a_longer_accented_word_gets_no_sentence_gap() -> None:
    assert gapped("मुझे पानी चाहिए।", "पान") is None
    assert gapped("Un cafe\u0301 noir.", "cafe") is None
    assert shown("मुझे पानी चाहिए।", gapped("मुझे पानी चाहिए।", "पानी")) == "मुझे __________ चाहिए।"


def test_a_card_reveals_the_source_only_when_its_gap_works() -> None:
    gap = basic_card("strongly believe", "strongly believe", "We strongly believe it works.", "en")
    assert gap and (gap.text, front(gap)) == (
        "We strongly believe it works.",
        "We __________ it works.",
    )
    alone = basic_card("believe", "belive", "We believed it.", "en")
    assert alone and (alone.text, front(alone)) == ("believe", "be___ve")
    assert alone.correction and alone.correction.original == "belive"
    assert basic_card("I", "I", None, "en") is None


def test_an_inflected_sentence_gap_reveals_the_sentence_and_studies_the_target() -> None:
    source = "She came up with a brilliant plan overnight."
    card = basic_card("come up with", "come up with", source, "en", "came up with")
    assert card and (card.target, card.text, front(card)) == (
        "come up with",
        source,
        "She __________ a brilliant plan overnight.",
    )


def test_a_sentence_gap_needs_no_instruction_and_has_an_easier_partial_form() -> None:
    sentence = "We strongly believe it works."
    found = answer(source=sentence, source_span="strongly believe", source_usable=True)
    card = recognized_card(found, work(f"strongly believe — {sentence}", "ru"))
    assert (front(card), card.instruction) == ("We __________ it works.", None)
    assert masked(card.text, card.easier_spans()) == "We st____ly be___ve it works."


def test_a_gap_of_one_letter_has_nothing_easier() -> None:
    card = basic_card("I", "I", "Here I am.", "en")
    assert card and (front(card), card.easier) == ("Here __________ am.", [])


@pytest.mark.parametrize(
    ("language", "instruction"),
    [("en", "Say the whole word or phrase."), ("ru", "Произнесите слово или фразу целиком.")],
)
def test_a_partial_form_asks_for_the_whole_wording(language: str, instruction: str) -> None:
    card = recognized_card(answer(), work("strongly believe", language))
    assert (front(card), card.instruction) == ("st____ly be___ve", instruction)


def answer(**changes: object) -> dict[str, object]:
    return {
        "outcome": "accept",
        "original_span": "strongly believe",
        "target": "strongly believe",
        "source": "",
        "source_span": "",
        "source_usable": False,
        "reason": "",
        **changes,
    }


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"outcome": "maybe"}, "The recognition answer has no outcome"),
        ({"source_usable": "yes"}, "missing required fields"),
        ({"original_span": "firmly believe"}, "cannot be traced to the submitted text"),
        ({"source": "We firmly believe."}, "source sentence cannot be traced"),
        ({"source_usable": True}, "confirms a source that was not supplied"),
        ({"target": " strongly believe"}, "lacks the original span or the confirmed target"),
        ({"outcome": "reject", "target": "", "reason": " "}, "The rejection gives no reason"),
    ],
)
def test_malformed_recognition_cannot_publish_or_reject(
    changes: dict[str, object], problem: str
) -> None:
    found = recognition_problem(answer(**changes), "strongly believe")
    assert found is not None and problem in found
    with pytest.raises(PreparationError) as raised:
        recognized_card(answer(**changes), work("strongly believe"))
    assert raised.value.retry_helps


def test_a_rejection_is_a_language_decision() -> None:
    rejected = answer(outcome="reject", original_span="", target="", reason="Not English.")
    with pytest.raises(PreparationError, match="Not English.") as raised:
        recognized_card(rejected, work("zzqx"))
    assert not raised.value.retry_helps


def test_a_source_too_long_for_a_card_leaves_the_target_alone() -> None:
    source = "We strongly believe " + "and so on " * 60 + "it."
    accepted = answer(source=source, source_span="strongly believe", source_usable=True)
    card = recognized_card(accepted, work(f"strongly believe — {source}"))
    assert (card.text, front(card)) == ("strongly believe", "st____ly be___ve")


@pytest.mark.parametrize("language", ["en", "ru"])
def test_a_target_too_long_for_a_card_says_so_in_the_native_language(language: str) -> None:
    target = " ".join(["strongly"] * 30)
    with pytest.raises(PreparationError) as raised:
        recognized_card(answer(original_span=target, target=target), work(target, language))
    assert str(raised.value) == message("too_long", language)
    assert not raised.value.retry_helps


@pytest.mark.parametrize("language", ["en", "ru"])
def test_a_target_without_a_hiding_cue_says_so_in_the_native_language(language: str) -> None:
    with pytest.raises(PreparationError) as raised:
        recognized_card(answer(original_span="I", target="I"), work("I", language))
    assert str(raised.value) == message("no_safe_cue", language)
    assert not raised.value.retry_helps


def test_inbox_reasons_have_english_and_russian_texts() -> None:
    assert message("too_long", "en") == "The text is too long for one card."
    assert message("too_long", "ru") == "Текст слишком длинный для одной карточки."
    assert message("no_safe_cue", "ru") != message("no_safe_cue", "en")


@pytest.mark.parametrize(("target", "partial"), [("See", "S_e"), ("Tee", "T_e"), ("an", "a_")])
def test_a_lone_short_word_keeps_a_partial_form_without_showing_itself(
    target: str, partial: str
) -> None:
    card = basic_card(target, target, None, "ru")
    assert card and front(card) == partial and card.text == target


def test_short_words_inside_a_phrase_keep_their_reviewed_form() -> None:
    assert shown("on the fence", partial_form("on the fence")) == "o_ t__ f___e"


def test_a_separable_verb_split_in_its_sentence_falls_back_to_a_partial_form() -> None:
    sentence = "Ich rufe dich morgen an."
    found = answer(
        original_span="anrufen",
        target="anrufen",
        source=sentence,
        source_span="rufe",
        source_usable=True,
    )
    card = recognized_card(found, work(f"anrufen — {sentence}", "ru"))
    assert (card.text, front(card)) == ("anrufen", "an___en")
    assert card.instruction == "Произнесите слово или фразу целиком."


@pytest.mark.parametrize("target", ["word", "phrase", "whole"])
def test_an_instruction_naming_the_target_falls_back_to_the_plain_one(target: str) -> None:
    card = basic_card(target, target, None, "en")
    assert card and card.instruction == "Say the missing wording."


@pytest.mark.parametrize(
    ("target", "typed", "source", "partial"),
    [
        ("Hund", "hund", "Der hund bellt laut.", "H__d"),
        ("definitely", "definately", "I definately agree.", "def_____ly"),
        ("definitely", "definately", "I Definately agree.", "def_____ly"),
    ],
)
def test_a_source_with_the_typo_is_neither_shown_nor_spoken(
    target: str, typed: str, source: str, partial: str
) -> None:
    card = confirmed_card(target, typed, source, typed, "ru")
    assert (card.text, front(card)) == (target, partial)
    assert card.correction is not None
    assert typed not in card.model_dump_json(exclude={"correction"})


def test_a_corrected_target_keeps_a_source_without_the_typo() -> None:
    card = confirmed_card("Hund", "hund", "Der Hund bellt laut.", "Hund", "ru")
    assert (card.text, front(card)) == ("Der Hund bellt laut.", "Der __________ bellt laut.")
