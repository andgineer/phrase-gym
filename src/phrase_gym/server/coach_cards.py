import json

from phrase_gym.contracts.coach_contracts import BasicCard, CoachResult, CoachWork
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.server.publication import PreparedCard, phrase_content
from phrase_gym.server.reference_audio import ImportConflictError, decode_reference


def _basic_content(card: BasicCard) -> dict[str, object]:
    return {
        "source_label": "",
        "source_link": None,
        "text": card.text,
        "explanation": "",
        "detailed_explanation": None,
        "cues_json": json.dumps([{"situation": card.cue}]),
        "hints_json": "[]",
        "contexts_json": "[]",
        "variants_json": "[]",
        "search_primary": search_key(card.text),
        "search_text": search_key(card.text, card.target, card.cue),
        "instruction": card.instruction,
    }


def card_content(result: CoachResult) -> dict[str, object]:
    if result.phrase is not None:
        return phrase_content(result.phrase)
    if result.basic is not None:
        return _basic_content(result.basic)
    raise ImportConflictError("A Coach result needs a card.")


def coach_card(work: CoachWork, result: CoachResult) -> PreparedCard:
    package_id = work.package_id
    correction = result.corrected()
    if correction and search_key(correction.original) not in search_key(work.text):
        raise ImportConflictError(
            "The corrected original must be whole words of the submitted text.",
        )
    if result.phrase is not None and result.phrase.item_id != package_id:
        raise ImportConflictError(f"phrases.item_id must be {package_id}.")
    content = card_content(result)
    return PreparedCard(package_id, content, decode_reference(package_id, result.reference))
