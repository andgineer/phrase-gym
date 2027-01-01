import random
from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.server.appearance import next_appearance, show_phrase
from phrase_gym.server.learning_steps import is_rehearsal
from phrase_gym.server.practice_contracts import PracticeState
from phrase_gym.server.practice_state import practice_state
from phrase_gym.server.practice_views import load_view, start_traversal
from phrase_gym.server.records import PhraseRecord, fetch_one
from phrase_gym.server.scheduling import learning_day, learning_zone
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
            zone = learning_zone(connection)
            day = learning_day(zone, now)
            language = phrase.language
            view = load_view(connection, language)
            today = view is not None and view.learning_date == day
            # Coming back to a card left unfinished today resumes it with its puzzle.
            if not (view and today and view.practice and view.phrase_id == phrase.id):
                # Replacing the active phrase closes its language's regular view ungraded.
                origin = view.origin if view and today else "daily"
                start_traversal(connection, day, language, origin, None)
                rehearsal = is_rehearsal(zone, phrase, now)
                shown = next_appearance(phrase, practice=True, rehearsal=rehearsal)
                show_phrase(connection, phrase, shown, self.rng)
            return practice_state(connection, now, zone, language)
