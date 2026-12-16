import json
import sqlite3
from dataclasses import asdict, dataclass

from phrase_gym.server.coach_notices import coach_notice
from phrase_gym.server.lesson_membership import COACH_SOURCE_ID


@dataclass(frozen=True, slots=True)
class Receipt:
    """How a finished Coach request ended, kept only on its live card or temporary notice."""

    lesson_id: str | None
    # Digest of the submitted material; unknown for requests finished before it was recorded.
    submission: str | None
    # The accepted result's ID and digest; none for a rejection.
    result: str | None

    def dump(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def load(cls, text: str) -> "Receipt":
        return cls(**json.loads(text))


def published_card(connection: sqlite3.Connection, request_id: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM phrases WHERE source_id=? AND item_id=?",
        (COACH_SOURCE_ID, request_id),
    ).fetchone()


def finished_receipts(connection: sqlite3.Connection, request_id: str) -> list[Receipt]:
    """Receipts on the live evidence of a finished request: its notice and its own card."""
    receipts = []
    notice = coach_notice(connection, request_id)
    if notice is not None:
        receipts.append(Receipt.load(notice.receipt))
    card = published_card(connection, request_id)
    if card is not None:
        stored = card["coach_receipt"]
        receipts.append(Receipt.load(stored) if stored else Receipt(None, None, None))
    return receipts
