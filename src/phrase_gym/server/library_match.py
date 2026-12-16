import json
import sqlite3
from collections.abc import Mapping

from phrase_gym.contracts.languages import LearningLanguage

TEXT_COLUMNS = ("text", "instruction", "explanation", "detailed_explanation")
JSON_COLUMNS = ("cues_json", "hints_json", "contexts_json")


def _absent_lines_dropped(value: object) -> object:
    # An earlier card may store an absent partner line as null rather than leaving it out.
    if isinstance(value, list):
        return [
            {key: part for key, part in item.items() if part is not None}
            if isinstance(item, dict)
            else item
            for item in value
        ]
    return value


def study_content(card: Mapping[str, object]) -> tuple[object, ...]:
    """What the learner studies on a card; lesson, audio, identities and schedule are left out."""
    texts = tuple(card.get(column) for column in TEXT_COLUMNS)
    structured = tuple(
        _absent_lines_dropped(json.loads(str(card[column]))) for column in JSON_COLUMNS
    )
    return texts + structured


def library_match(
    connection: sqlite3.Connection,
    language: LearningLanguage,
    card: Mapping[str, object],
) -> str | None:
    wanted = study_content(card)
    for row in connection.execute(
        "SELECT * FROM phrases WHERE language=? AND text=? ORDER BY created_at, id",
        (language, card["text"]),
    ):
        if study_content(dict(row)) == wanted:
            return row["id"]
    return None
