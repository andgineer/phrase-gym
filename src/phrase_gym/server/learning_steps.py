import random
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from phrase_gym.server.contracts import Stage
from phrase_gym.server.practice_contracts import Rating
from phrase_gym.server.puzzles import choose, easier_puzzles, has_other_support
from phrase_gym.server.records import PhraseRecord, SentenceRecord
from phrase_gym.server.scheduling import effective_due

FOLLOWING: dict[Stage, Stage] = {"discover": "reconstruct", "reconstruct": "recall"}


def is_rehearsal(zone: ZoneInfo, phrase: PhraseRecord, now: datetime) -> bool:
    """Library Practice ahead of the next due visit, whose help and variety it must not use up."""
    return phrase.studied_at is not None and effective_due(zone, phrase) > now


def finish_step(connection: sqlite3.Connection, phrase: PhraseRecord, stage: Stage) -> None:
    connection.execute(
        "UPDATE phrases SET next_stage=? WHERE id=?",
        (FOLLOWING[stage], phrase.id),
    )


def missed_in_a_row(phrase: PhraseRecord, rating: Rating) -> int:
    return phrase.misses + 1 if rating == "not_yet" else 0


def stage_after_grade(misses: int) -> Stage:
    return "reconstruct" if misses else "recall"


def is_repeated_miss(phrase: PhraseRecord) -> bool:
    return phrase.misses > 1


def _after_a_miss(
    sentences: Sequence[SentenceRecord],
    phrase: PhraseRecord,
    last: SentenceRecord,
    rng: random.Random,
) -> SentenceRecord:
    helpful = [item for item in sentences if easier_puzzles(item)] or list(sentences)
    clearest = helpful[0]
    if not is_repeated_miss(phrase):
        return last if last in helpful else clearest
    if last != clearest:
        return clearest
    return last if has_other_support(last) else choose(rng, helpful, last)


def choose_sentence(
    sentences: Sequence[SentenceRecord],
    phrase: PhraseRecord,
    stage: Stage,
    rng: random.Random,
) -> SentenceRecord:
    """One sentence teaches the item until it is recalled; later visits vary it."""
    last = next((item for item in sentences if item.id == phrase.last_sentence_id), None)
    if last is None or stage == "discover":
        # Authors put the clearest sentence first.
        return sentences[0]
    if stage == "reconstruct" and phrase.misses:
        return _after_a_miss(sentences, phrase, last, rng)
    if stage == "recall" and phrase.studied_at and not phrase.misses:
        return choose(rng, sentences, last)
    return last
