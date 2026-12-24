import json
import sqlite3

from phrase_gym.contracts.sentence_gaps import masked
from phrase_gym.server.contracts import Prompt
from phrase_gym.server.records import SentenceRecord, fetch_all, fetch_one


def phrase_sentences(connection: sqlite3.Connection, phrase_id: str) -> list[SentenceRecord]:
    return fetch_all(
        connection,
        SentenceRecord,
        "SELECT * FROM sentences WHERE phrase_id=? ORDER BY position",
        (phrase_id,),
    )


def find_sentence(
    connection: sqlite3.Connection,
    sentence_id: str | None,
) -> SentenceRecord | None:
    return fetch_one(
        connection,
        SentenceRecord,
        "SELECT * FROM sentences WHERE id=?",
        (sentence_id,),
    )


def sentence_prompt(sentence: SentenceRecord) -> Prompt:
    """The front of the card, derived from the spoken text so that it can never disagree."""
    return Prompt(
        text=masked(sentence.text, json.loads(sentence.hidden_json)),
        meaning=sentence.meaning,
        situation=sentence.situation,
        partner_line=sentence.partner_line,
    )


def reference_url(sentence: SentenceRecord) -> str:
    return f"/api/sentences/{sentence.id}/reference"
