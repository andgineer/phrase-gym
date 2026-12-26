import json
from dataclasses import dataclass

from phrase_gym.contracts.coach_contracts import BASIC_SENTENCE, BasicCard
from phrase_gym.contracts.import_contracts import ImportPhrase
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.contracts.sentence_contracts import ImportSentence, spans_of


@dataclass(frozen=True, slots=True)
class SentenceContent:
    # Names the sentence's reference in the submission; the Library gives it its own identity.
    key: str
    columns: dict[str, object]


@dataclass(frozen=True, slots=True)
class ItemContent:
    """What the learner studies in one item, as Library columns without identities."""

    columns: dict[str, object]
    sentences: tuple[SentenceContent, ...]


def _sentence(sentence: ImportSentence) -> SentenceContent:
    easier = [
        {"hidden": spans_of(sentence.text, puzzle.hidden), "hints": puzzle.hints}
        for puzzle in sentence.easier
    ]
    return SentenceContent(
        sentence.sentence_id,
        {
            "text": sentence.text,
            "hidden_json": json.dumps(spans_of(sentence.text, sentence.hidden)),
            "meaning": sentence.meaning,
            "situation": sentence.situation,
            "partner_line": sentence.partner_line,
            "instruction": None,
            "hints_json": json.dumps(sentence.hints),
            "easier_json": json.dumps(easier),
        },
    )


def phrase_content(
    phrase: ImportPhrase,
    source_label: str = "",
    source_link: str | None = None,
) -> ItemContent:
    texts = [sentence.text for sentence in phrase.sentences]
    support = [
        part
        for sentence in phrase.sentences
        for part in (sentence.meaning, sentence.situation, sentence.partner_line)
    ]
    return ItemContent(
        {
            "source_label": source_label,
            "source_link": source_link,
            "target": phrase.target,
            "explanation": phrase.explanation,
            "detailed_explanation": phrase.detailed_explanation,
            "contexts_json": json.dumps(phrase.usage_contexts),
            "search_primary": search_key(phrase.target, *texts, *phrase.usage_contexts),
            "search_text": search_key(
                phrase.target,
                *texts,
                *phrase.usage_contexts,
                phrase.explanation,
                phrase.detailed_explanation,
                *support,
            ),
        },
        tuple(_sentence(sentence) for sentence in phrase.sentences),
    )


def basic_content(card: BasicCard) -> ItemContent:
    spans = card.easier_spans()
    easier = [{"hidden": spans, "hints": []}] if spans else []
    return ItemContent(
        {
            "source_label": "",
            "source_link": None,
            "target": card.target,
            "explanation": "",
            "detailed_explanation": None,
            "contexts_json": "[]",
            "search_primary": search_key(card.target, card.text),
            "search_text": search_key(card.target, card.text),
        },
        (
            SentenceContent(
                BASIC_SENTENCE,
                {
                    "text": card.text,
                    "hidden_json": json.dumps(card.spans()),
                    "meaning": None,
                    "situation": None,
                    "partner_line": None,
                    "instruction": card.instruction,
                    "hints_json": "[]",
                    "easier_json": json.dumps(easier),
                },
            ),
        ),
    )
