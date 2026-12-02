import json
from pathlib import Path

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.search_terms import query_terms, word_prefix_filter
from phrase_gym.server.contracts import (
    PhraseDetails,
    PhrasePage,
    PhraseSummary,
    RecordingPage,
)
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID
from phrase_gym.server.recording_views import saved_recording
from phrase_gym.server.records import RecordingRecord, ShownPhraseRecord, fetch_all, fetch_one
from phrase_gym.server.scheduling import effective_due, learning_day
from phrase_gym.server.storage import Database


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
        with self.database.read() as connection:
            rows = connection.execute(
                "SELECT phrases.id, phrases.text, phrases.contexts_json, "  # noqa: S608
                f"lessons.title AS lesson_title, CASE WHEN {primary} THEN 0 ELSE 1 END AS rank "
                "FROM phrases JOIN lessons ON lessons.id=phrases.lesson_id "
                f"WHERE {clause} ORDER BY rank, phrases.created_at, phrases.position, phrases.id "
                "LIMIT ? OFFSET ?",
                (*primary_parameters, *parameters, limit + 1, offset),
            ).fetchall()
        return PhrasePage(
            items=[
                PhraseSummary(
                    id=row["id"],
                    text=row["text"],
                    usage_contexts=json.loads(row["contexts_json"]),
                    lesson_title=row["lesson_title"],
                )
                for row in rows[:limit]
            ],
            next_offset=offset + limit if len(rows) > limit else None,
        )

    def phrase(self, phrase_id: str) -> PhraseDetails | None:
        with self.database.read() as connection:
            row = fetch_one(
                connection,
                ShownPhraseRecord,
                "SELECT phrases.*, lessons.title AS lesson_title FROM phrases "
                "JOIN lessons ON lessons.id=phrases.lesson_id WHERE phrases.id=?",
                (phrase_id,),
            )
            if row is None:
                return None
            due = (
                learning_day(connection, effective_due(connection, row)) if row.studied_at else None
            )
        return PhraseDetails(
            id=row.id,
            text=row.text,
            explanation=row.explanation,
            detailed_explanation=row.detailed_explanation,
            usage_contexts=json.loads(row.contexts_json),
            lesson_id=row.lesson_id,
            lesson_title=row.lesson_title,
            source_label=None if row.source_id == COACH_SOURCE_ID else row.source_label,
            source_link=row.source_link,
            reference_url=f"/api/phrases/{row.id}/reference",
            studied=bool(row.studied_at),
            due_date=due,
        )

    def recordings(self, phrase_id: str, offset: int, limit: int) -> RecordingPage | None:
        with self.database.read() as connection:
            if not connection.execute("SELECT 1 FROM phrases WHERE id=?", (phrase_id,)).fetchone():
                return None
            rows = fetch_all(
                connection,
                RecordingRecord,
                "SELECT * FROM recordings WHERE phrase_id=? "
                "ORDER BY julianday(captured_at) DESC, id DESC LIMIT ? OFFSET ?",
                (phrase_id, limit + 1, offset),
            )
            items = [saved_recording(connection, row) for row in rows[:limit]]
        return RecordingPage(
            items=items,
            next_offset=offset + limit if len(rows) > limit else None,
        )

    def reference(self, phrase_id: str) -> Path | None:
        with self.database.read() as connection:
            row = connection.execute(
                "SELECT reference_path FROM phrases WHERE id=?",
                (phrase_id,),
            ).fetchone()
        return Path(row["reference_path"]) if row else None
