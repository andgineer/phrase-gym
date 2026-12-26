from phrase_gym.contracts.coach_contracts import CoachResult, CoachWork
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.server.item_content import ItemContent, basic_content, phrase_content
from phrase_gym.server.publication import PreparedCard
from phrase_gym.server.reference_audio import ImportConflictError, decode_references


def card_content(result: CoachResult) -> ItemContent:
    if result.phrase is not None:
        return phrase_content(result.phrase)
    if result.basic is not None:
        return basic_content(result.basic)
    raise ImportConflictError("A Coach result needs a card.")


def coach_card(work: CoachWork, result: CoachResult) -> PreparedCard:
    package_id = work.package_id
    correction = result.corrected()
    if correction and search_key(correction.original) not in search_key(work.text):
        raise ImportConflictError(
            "The corrected original must be whole words of the submitted text.",
        )
    if result.phrase is not None:
        if result.phrase.item_id != package_id:
            raise ImportConflictError(f"phrases.item_id must be {package_id}.")
        problems = [
            problem
            for sentence in result.phrase.sentences
            for problem in sentence.front_problems(work.learning_language)
        ]
        if problems:
            raise ImportConflictError("; ".join(problems))
    content = card_content(result)
    sentences = {package_id: [sentence.key for sentence in content.sentences]}
    decoded = decode_references(sentences, {package_id: result.references})
    return PreparedCard(package_id, content, decoded[package_id])
