import sqlite3
from uuid import uuid4

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.server.lesson_contracts import LessonDestination

COACH_SOURCE_ID = "phrase-gym-coach"


class UnknownLessonError(KeyError):
    pass


def eligible(
    connection: sqlite3.Connection,
    lesson_id: str | None,
    language: LearningLanguage,
) -> bool:
    return (
        connection.execute(
            "SELECT 1 FROM lesson_languages WHERE lesson_id=? AND language=?",
            (lesson_id, language),
        ).fetchone()
        is not None
    )


def require_lesson(
    connection: sqlite3.Connection,
    lesson_id: str | None,
    language: LearningLanguage,
) -> None:
    if lesson_id is not None and not eligible(connection, lesson_id, language):
        raise UnknownLessonError(lesson_id)


def add_language(
    connection: sqlite3.Connection,
    lesson_id: str,
    language: LearningLanguage,
) -> None:
    connection.execute(
        "INSERT OR IGNORE INTO lesson_languages (lesson_id, language) VALUES (?,?)",
        (lesson_id, language),
    )


def resolve_destination(
    connection: sqlite3.Connection,
    destination: LessonDestination,
    language: LearningLanguage,
    created_at: str,
) -> str:
    if destination.kind == "existing":
        require_lesson(connection, destination.lesson_id, language)
        return destination.lesson_id
    identifier = str(uuid4())
    connection.execute(
        "INSERT INTO lessons (id,source_id,lesson_key,title,source_label,search_text,"
        "created_at,position) VALUES (?,?,?,?,'',?,?,0)",
        (
            identifier,
            COACH_SOURCE_ID,
            identifier,
            destination.name,
            search_key(destination.name),
            created_at,
        ),
    )
    add_language(connection, identifier, language)
    return identifier
