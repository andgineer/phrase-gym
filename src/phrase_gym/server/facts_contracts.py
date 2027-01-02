from typing import Literal

from phrase_gym.contracts.strict_model import StrictModel
from phrase_gym.server.contracts import CardKind, PracticeMode
from phrase_gym.server.practice_contracts import Rating


class PracticeDay(StrictModel):
    learning_date: str
    practiced: bool


class PracticeStreak(StrictModel):
    current: int
    best: int
    recent_days: list[PracticeDay]


class PracticeWeek(StrictModel):
    practice_days: int
    # None while no target is chosen or the chosen one is paused.
    target: int | None


class PracticeTotals(StrictModel):
    completions: int
    new_attempts: int
    recalls: int
    easy: int
    got_it: int
    effort: int
    not_yet: int
    recordings: int


class CumulativeWork(PracticeTotals):
    practice_days: int


class LibraryCounts(StrictModel):
    phrase_count: int
    due_count: int
    later_count: int
    new_count: int
    long_term_count: int


class ImportNotice(StrictModel):
    package_id: str
    kind: Literal["coach", "package"]
    label: str
    error: str
    retry_helps: bool


class PracticeFacts(StrictModel):
    learning_date: str
    streak: PracticeStreak
    week: PracticeWeek
    today: PracticeTotals
    work: CumulativeWork
    library: LibraryCounts
    notices: list[ImportNotice]
    fresh_until: str


class StudiedPhrase(StrictModel):
    completion_id: str
    phrase_id: str
    text: str
    lesson_title: str
    mode: PracticeMode
    kind: CardKind
    rating: Rating


class StudiedPage(StrictModel):
    items: list[StudiedPhrase]
    next_offset: int | None


class PracticeToday(StrictModel):
    learning_date: str
    due_count: int
    new_count: int
    extra_available: bool
    message: str
    fresh_until: str
    coach_pending: int
