import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import CardKind, PracticeMode, Stage
from phrase_gym.server.practice_contracts import Rating

CoachNoticeOutcome = Literal["corrected", "in_library", "rejected"]


@dataclass(frozen=True, slots=True)
class ScheduleRecord:
    studied_at: str | None
    due_at: str | None
    last_review: str | None


@dataclass(frozen=True, slots=True)
class LessonScheduleRecord(ScheduleRecord):
    lesson_id: str


@dataclass(frozen=True, slots=True)
class PhraseRecord(ScheduleRecord):
    id: str
    lesson_id: str
    source_id: str
    item_id: str
    source_label: str
    source_link: str | None
    language: LearningLanguage
    target: str
    explanation: str
    detailed_explanation: str | None
    contexts_json: str
    search_primary: str
    search_text: str
    created_at: str
    position: int
    fsrs_json: str | None
    last_sentence_id: str | None
    next_stage: Stage
    # Scheduled recalls missed in a row.
    misses: int
    # How the Coach request that created the card finished, so its replays are checked exactly.
    coach_receipt: str | None


@dataclass(frozen=True, slots=True)
class ShownPhraseRecord(PhraseRecord):
    lesson_title: str


@dataclass(frozen=True, slots=True)
class SentenceRecord:
    id: str
    phrase_id: str
    position: int
    text: str
    hidden_json: str
    # Basic Coach cards have no meaning; a generic instruction stands in for it.
    meaning: str | None
    situation: str | None
    partner_line: str | None
    instruction: str | None
    hints_json: str
    easier_json: str
    reference_path: str
    # What earlier appearances showed, so that the next one can differ.
    last_hint: str | None
    last_easier_puzzle: int | None
    last_easier_hint: str | None


@dataclass(frozen=True, slots=True)
class LessonRecord:
    id: str
    source_id: str
    lesson_key: str
    title: str
    source_label: str
    search_text: str
    created_at: str
    position: int


@dataclass(frozen=True, slots=True)
class ViewRecord:
    language: LearningLanguage
    traversal_id: str
    learning_date: str
    origin: PracticeMode
    lesson_id: str | None
    skipped_json: str
    # Phrases rebuilt from an easier puzzle in this traversal, up to their recall.
    awaiting_json: str
    phrase_id: str | None
    sentence_id: str | None
    view_token: str | None
    kind: CardKind | None
    stage: Stage | None
    practice: int
    revealed: int
    puzzle_index: int | None
    hint_index: int | None
    # The easier puzzle that came just before this recall.
    easier_index: int | None
    easier_hint_index: int | None


@dataclass(frozen=True, slots=True)
class RecordingRecord:
    id: str
    phrase_id: str
    sentence_id: str
    view_token: str
    captured_at: str
    mime_type: str
    duration_ms: int | None
    complete: int
    capture_settings_json: str
    path: str
    byte_length: int
    sha256: str
    mode: PracticeMode
    kind: CardKind
    stage: Stage
    prompt_json: str
    hint: str | None
    answer_snapshot: str


@dataclass(frozen=True, slots=True)
class PracticeLogRecord:
    id: str
    phrase_id: str | None
    target: str
    sentence_text: str
    lesson_title: str
    language: LearningLanguage
    completed_at: str
    learning_date: str
    mode: PracticeMode
    kind: CardKind
    rating: Rating
    fsrs_updated: int


@dataclass(frozen=True, slots=True)
class ImportRecord:
    package_id: str
    content_hash: str
    payload: str
    status: str
    error: str | None
    added_count: int | None
    created_at: str
    result_id: str | None
    result_hash: str | None
    kind: str
    retry_helps: int
    destination_id: str | None


@dataclass(frozen=True, slots=True)
class CoachNoticeRecord:
    request_id: str
    outcome: CoachNoticeOutcome
    text: str
    learning_language: LearningLanguage
    reason: str | None
    correction_json: str | None
    # The card a correction or an exact match points to; deleting it removes the notice.
    phrase_id: str | None
    receipt: str
    created_at: str


# The record's fields must equal the query's columns; a mismatch raises instead of dropping data.
def fetch_one[T](
    connection: sqlite3.Connection,
    record: type[T],
    sql: str,
    parameters: Sequence[object] = (),
) -> T | None:
    row = connection.execute(sql, parameters).fetchone()
    return None if row is None else record(**dict(row))


def fetch_all[T](
    connection: sqlite3.Connection,
    record: type[T],
    sql: str,
    parameters: Sequence[object] = (),
) -> list[T]:
    return [record(**dict(row)) for row in connection.execute(sql, parameters)]
