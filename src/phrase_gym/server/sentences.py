import sqlite3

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


def reference_url(sentence: SentenceRecord) -> str:
    return f"/api/sentences/{sentence.id}/reference"
