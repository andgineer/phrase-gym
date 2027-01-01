import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.server.learning_steps import missed_in_a_row, stage_after_grade
from phrase_gym.server.practice_contracts import CompletionReceipt, Rating
from phrase_gym.server.practice_views import StaleViewError
from phrase_gym.server.records import PhraseRecord, ShownPhraseRecord
from phrase_gym.server.scheduling import graded_today, learning_day, schedule
from phrase_gym.server.sentences import find_sentence


def apply_rating(
    connection: sqlite3.Connection,
    phrase: PhraseRecord,
    rating: Rating,
    now: datetime,
    zone: ZoneInfo,
) -> bool:
    """Whether the rating changed the schedule; only the first one each learning day does."""
    if graded_today(zone, phrase, learning_day(zone, now)):
        return False
    fsrs_json, due = schedule(connection, zone, phrase.fsrs_json, rating, now)
    misses = missed_in_a_row(phrase, rating)
    connection.execute(
        "UPDATE phrases SET fsrs_json=?, due_at=?, last_review=?, misses=?, next_stage=?, "
        "studied_at=COALESCE(studied_at, ?) WHERE id=?",
        (
            fsrs_json,
            due,
            now.isoformat(),
            misses,
            stage_after_grade(misses),
            now.isoformat(),
            phrase.id,
        ),
    )
    return True


def log_grade(
    connection: sqlite3.Connection,
    receipt: CompletionReceipt,
    phrase: ShownPhraseRecord,
    now: datetime,
) -> None:
    sentence = find_sentence(connection, receipt.sentence_id)
    if sentence is None:
        raise StaleViewError("This card is no longer current. Open Daily to continue.")
    connection.execute(
        "INSERT INTO practice_log (id, phrase_id, target, sentence_text, lesson_title, "
        "completed_at, learning_date, kind, rating, fsrs_updated, mode, language) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            receipt.completion_id,
            phrase.id,
            phrase.target,
            sentence.text,
            phrase.lesson_title,
            now.isoformat(),
            receipt.learning_date,
            receipt.kind,
            receipt.rating,
            int(receipt.fsrs_updated),
            receipt.mode,
            phrase.language,
        ),
    )
