import random
from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.server.contracts import CardKind
from phrase_gym.server.practice_contracts import PracticeState
from phrase_gym.server.practice_state import practice_state
from phrase_gym.server.practice_views import Appearance, load_view, show_phrase, start_traversal
from phrase_gym.server.puzzles import USUAL_SUPPORT
from phrase_gym.server.records import PhraseRecord, fetch_one
from phrase_gym.server.scheduling import learning_day
from phrase_gym.server.storage import Database


class UnknownPhraseError(KeyError):
    pass


class PhrasePractice:
    def __init__(
        self,
        database: Database,
        clock: Callable[[], datetime] | None = None,
        rng: random.Random | None = None,
    ):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))
        self.rng = rng or random.Random()  # noqa: S311

    def open(self, phrase_id: str) -> PracticeState:
        with self.database.write() as connection:
            phrase = fetch_one(
                connection,
                PhraseRecord,
                "SELECT * FROM phrases WHERE id=?",
                (phrase_id,),
            )
            if phrase is None:
                raise UnknownPhraseError(phrase_id)
            now = self.clock()
            day = learning_day(connection, now)
            language = phrase.language
            view = load_view(connection, language)
            origin = view.origin if view is not None and view.learning_date == day else "daily"
            start_traversal(connection, day, language, origin, None)
            # Replacing the active phrase closes its language's unfinished regular view ungraded.
            kind: CardKind = "recall" if phrase.studied_at else "new"
            shown = Appearance(kind, USUAL_SUPPORT[kind], practice=True)
            show_phrase(connection, phrase, shown, self.rng)
            return practice_state(connection, now, day, language)
