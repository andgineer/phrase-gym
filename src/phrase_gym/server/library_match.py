import sqlite3

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.item_content import ItemContent
from phrase_gym.server.records import PhraseRecord, SentenceRecord, fetch_all
from phrase_gym.server.sentences import phrase_sentences

ITEM_COLUMNS = ("target", "explanation", "detailed_explanation", "contexts_json")
SENTENCE_COLUMNS = (
    "text",
    "hidden_json",
    "meaning",
    "situation",
    "partner_line",
    "instruction",
    "hints_json",
    "easier_json",
)


def _same_sentence(stored: SentenceRecord, wanted: dict[str, object]) -> bool:
    return all(getattr(stored, column) == wanted[column] for column in SENTENCE_COLUMNS)


def library_match(
    connection: sqlite3.Connection,
    language: LearningLanguage,
    item: ItemContent,
) -> str | None:
    """The item with the same study content; lesson, audio and schedule do not matter."""
    for phrase in fetch_all(
        connection,
        PhraseRecord,
        "SELECT * FROM phrases WHERE language=? AND target=? ORDER BY created_at, id",
        (language, item.columns["target"]),
    ):
        if any(getattr(phrase, column) != item.columns[column] for column in ITEM_COLUMNS):
            continue
        stored = phrase_sentences(connection, phrase.id)
        if len(stored) == len(item.sentences) and all(
            _same_sentence(sentence, wanted.columns)
            for sentence, wanted in zip(stored, item.sentences, strict=True)
        ):
            return phrase.id
    return None
