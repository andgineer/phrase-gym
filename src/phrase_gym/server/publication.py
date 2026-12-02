import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from phrase_gym.contracts.import_contracts import ImportPhrase, PhrasePackage
from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.search_terms import search_key
from phrase_gym.server.lesson_membership import add_language
from phrase_gym.server.reference_audio import ImportConflictError
from phrase_gym.server.storage import write_private


@dataclass(frozen=True, slots=True)
class PreparedCard:
    item_id: str
    # Phrase columns describing the content; identities and positions are added on publication.
    content: dict[str, object]
    audio: bytes


@dataclass(frozen=True, slots=True)
class BatchPhrase:
    lesson_key: str
    card: PreparedCard


@dataclass(frozen=True, slots=True)
class Batch:
    package_id: str
    source_id: str
    source_label: str
    language: LearningLanguage
    lessons: list[tuple[str, str]]
    phrases: list[BatchPhrase]


@dataclass(frozen=True, slots=True)
class ReadyBatch:
    package_id: str
    source_id: str
    language: LearningLanguage
    cards: list[tuple[str, PreparedCard]]


def phrase_content(
    phrase: ImportPhrase,
    source_label: str = "",
    source_link: str | None = None,
) -> dict[str, object]:
    cue_text = [part for cue in phrase.cues for part in (cue.situation, cue.partner_line)]
    return {
        "source_label": source_label,
        "source_link": source_link,
        "text": phrase.text,
        "explanation": phrase.explanation,
        "detailed_explanation": phrase.detailed_explanation,
        "cues_json": json.dumps([cue.model_dump(exclude_none=True) for cue in phrase.cues]),
        "hints_json": json.dumps(phrase.recall_hints),
        "contexts_json": json.dumps(phrase.usage_contexts),
        "variants_json": "[]",
        "search_primary": search_key(phrase.text, *phrase.usage_contexts),
        "search_text": search_key(
            phrase.text,
            *phrase.usage_contexts,
            phrase.explanation,
            phrase.detailed_explanation,
            *cue_text,
        ),
    }


def package_batch(package: PhrasePackage, decoded: dict[str, bytes]) -> Batch:
    return Batch(
        package_id=package.package_id,
        source_id=package.source_id,
        source_label=package.source_label,
        language=package.learning_language,
        lessons=[(lesson.lesson_id, lesson.title) for lesson in package.lessons],
        phrases=[
            BatchPhrase(
                lesson.lesson_id,
                PreparedCard(
                    phrase.item_id,
                    phrase_content(
                        phrase,
                        package.source_label,
                        str(package.source_link) if package.source_link else None,
                    ),
                    decoded[phrase.item_id],
                ),
            )
            for lesson, phrase in package.phrases()
        ],
    )


def reject_identity_conflicts(connection: sqlite3.Connection, batch: Batch) -> None:
    for key, title in batch.lessons:
        existing = connection.execute(
            "SELECT title FROM lessons WHERE source_id=? AND lesson_key=?",
            (batch.source_id, key),
        ).fetchone()
        if existing and existing["title"] != title:
            raise ImportConflictError(
                f"lessons.{key}: this source lesson already exists as "
                f"“{existing['title']}”. Use that title or a new lesson_id; nothing was imported.",
            )
    reject_item_conflicts(connection, batch.source_id, (phrase.card for phrase in batch.phrases))


def reject_item_conflicts(
    connection: sqlite3.Connection,
    source_id: str,
    cards: Iterable[PreparedCard],
) -> None:
    for card in cards:
        existing = connection.execute(
            "SELECT text FROM phrases WHERE source_id=? AND item_id=?",
            (source_id, card.item_id),
        ).fetchone()
        if existing:
            raise ImportConflictError(
                f"phrases.{card.item_id}: this source item is already in the Library as "
                f"“{existing['text']}”. Delete that phrase first to import a replacement; "
                "nothing was imported.",
            )


def _external_lesson_ids(
    connection: sqlite3.Connection,
    batch: Batch,
    created_at: str,
) -> dict[str, str]:
    identities: dict[str, str] = {}
    for position, (key, title) in enumerate(batch.lessons):
        row = connection.execute(
            "SELECT id FROM lessons WHERE source_id=? AND lesson_key=?",
            (batch.source_id, key),
        ).fetchone()
        if row:
            identities[key] = row["id"]
            add_language(connection, row["id"], batch.language)
            continue
        identity = str(uuid4())
        connection.execute(
            "INSERT INTO lessons (id,source_id,lesson_key,title,source_label,search_text,"
            "created_at,position) VALUES (?,?,?,?,?,?,?,?)",
            (
                identity,
                batch.source_id,
                key,
                title,
                batch.source_label,
                search_key(title, batch.source_label),
                created_at,
                position,
            ),
        )
        add_language(connection, identity, batch.language)
        identities[key] = identity
    return identities


def ready_external_batch(
    connection: sqlite3.Connection,
    batch: Batch,
    created_at: str,
) -> ReadyBatch:
    lesson_ids = _external_lesson_ids(connection, batch, created_at)
    return ReadyBatch(
        batch.package_id,
        batch.source_id,
        batch.language,
        [(lesson_ids[phrase.lesson_key], phrase.card) for phrase in batch.phrases],
    )


def _insert_phrase(connection: sqlite3.Connection, row: dict[str, object]) -> None:
    columns = ",".join(row)
    placeholders = ",".join(f":{name}" for name in row)
    connection.execute(f"INSERT INTO phrases ({columns}) VALUES ({placeholders})", row)  # noqa: S608


@contextmanager
def publication_files() -> Iterator[list[Path]]:
    created: list[Path] = []
    try:
        yield created
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def publish_batch(
    connection: sqlite3.Connection,
    data_dir: Path,
    batch: ReadyBatch,
    result: tuple[str, str],
    created: list[Path],
) -> None:
    result_id, result_hash = result
    references = data_dir / "references"
    references.mkdir(mode=0o700, exist_ok=True)
    references.chmod(0o700)
    created_at = datetime.now(UTC).isoformat()
    for position, (lesson_id, card) in enumerate(batch.cards):
        # Fresh identities keep a replacement import away from paths awaiting cleanup.
        phrase_id = str(uuid4())
        destination = references / f"{phrase_id}.wav"
        created.append(destination)
        write_private(destination, card.audio)
        _insert_phrase(
            connection,
            {
                "id": phrase_id,
                "lesson_id": lesson_id,
                "source_id": batch.source_id,
                "item_id": card.item_id,
                "language": batch.language,
                **card.content,
                "reference_path": str(destination),
                "created_at": created_at,
                "position": position,
            },
        )
    connection.execute(
        "UPDATE imports SET status='added', error=NULL, added_count=?, "
        "result_id=?, result_hash=? WHERE package_id=?",
        (len(batch.cards), result_id, result_hash, batch.package_id),
    )
