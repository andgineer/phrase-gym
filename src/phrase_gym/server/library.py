import json
from pathlib import Path

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.search_terms import query_terms, search_key, word_prefix_filter
from phrase_gym.server.contracts import (
    PhraseDetails,
    PhrasePage,
    PhraseSummary,
    RecordingPage,
    SentenceDetails,
)
from phrase_gym.server.freshness import coach_pending
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID
from phrase_gym.server.recording_views import saved_recording
from phrase_gym.server.records import (
    RecordingRecord,
    SentenceRecord,
    ShownPhraseRecord,
    fetch_all,
    fetch_one,
)
from phrase_gym.server.scheduling import effective_due, learning_day, learning_zone
from phrase_gym.server.sentences import find_sentence, phrase_sentences, reference_url
from phrase_gym.server.storage import Database


def _matching_text(sentences: list[SentenceRecord], terms: list[str]) -> str:
    return next(
        (
            sentence.text
            for sentence in sentences
            if all(f" {term}" in search_key(sentence.text) for term in terms)
        ),
        sentences[0].text,
    )


class LibraryService:
    def __init__(self, database: Database):
        self.database = database

    def phrases(
        self,
        language: LearningLanguage,
        query: str,
        lesson_id: str | None,
        offset: int,
        limit: int,
    ) -> PhrasePage:
        terms = query_terms(query)
        clause, parameters = word_prefix_filter("phrases.search_text", terms)
        primary, primary_parameters = word_prefix_filter("phrases.search_primary", terms)
        clause += " AND phrases.language=?"
        parameters.append(language)
        if lesson_id:
            clause += " AND phrases.lesson_id=?"
            parameters.append(lesson_id)
        with self.database.snapshot() as connection:
            rows = connection.execute(
                "SELECT phrases.id, phrases.target, phrases.contexts_json, "  # noqa: S608
                f"lessons.title AS lesson_title, CASE WHEN {primary} THEN 0 ELSE 1 END AS rank "
                "FROM phrases JOIN lessons ON lessons.id=phrases.lesson_id "
                f"WHERE {clause} ORDER BY rank, phrases.created_at, phrases.position, phrases.id "
                "LIMIT ? OFFSET ?",
                (*primary_parameters, *parameters, limit + 1, offset),
            ).fetchall()
            texts = {
                row["id"]: _matching_text(phrase_sentences(connection, row["id"]), terms)
                for row in rows[:limit]
            }
            pending = coach_pending(connection)
        return PhrasePage(
            items=[
                PhraseSummary(
                    id=row["id"],
                    target=row["target"],
                    text=texts[row["id"]],
                    usage_contexts=json.loads(row["contexts_json"]),
                    lesson_title=row["lesson_title"],
                )
                for row in rows[:limit]
            ],
            next_offset=offset + limit if len(rows) > limit else None,
            coach_pending=pending,
        )

    def phrase(self, phrase_id: str) -> PhraseDetails | None:
        with self.database.snapshot() as connection:
            row = fetch_one(
                connection,
                ShownPhraseRecord,
                "SELECT phrases.*, lessons.title AS lesson_title FROM phrases "
                "JOIN lessons ON lessons.id=phrases.lesson_id WHERE phrases.id=?",
                (phrase_id,),
            )
            if row is None:
                return None
            zone = learning_zone(connection)
            due = learning_day(zone, effective_due(zone, row)) if row.studied_at else None
            sentences = phrase_sentences(connection, phrase_id)
        return PhraseDetails(
            id=row.id,
            target=row.target,
            sentences=[
                SentenceDetails(
                    id=sentence.id,
                    text=sentence.text,
                    reference_url=reference_url(sentence),
                )
                for sentence in sentences
            ],
            explanation=row.explanation,
            detailed_explanation=row.detailed_explanation,
            usage_contexts=json.loads(row.contexts_json),
            lesson_id=row.lesson_id,
            lesson_title=row.lesson_title,
            source_label=None if row.source_id == COACH_SOURCE_ID else row.source_label,
            source_link=row.source_link,
            studied=bool(row.studied_at),
            due_date=due,
        )

    def recordings(self, sentence_id: str, offset: int, limit: int) -> RecordingPage | None:
        with self.database.read() as connection:
            if find_sentence(connection, sentence_id) is None:
                return None
            rows = fetch_all(
                connection,
                RecordingRecord,
                "SELECT * FROM recordings WHERE sentence_id=? "
                "ORDER BY julianday(captured_at) DESC, id DESC LIMIT ? OFFSET ?",
                (sentence_id, limit + 1, offset),
            )
            zone = learning_zone(connection)
            items = [saved_recording(zone, row) for row in rows[:limit]]
        return RecordingPage(
            items=items,
            next_offset=offset + limit if len(rows) > limit else None,
        )

    def reference(self, sentence_id: str) -> Path | None:
        with self.database.read() as connection:
            sentence = find_sentence(connection, sentence_id)
        return Path(sentence.reference_path) if sentence else None
