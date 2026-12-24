import json
import random
from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.server.practice_contracts import PracticeCard, ViewAction, ViewOperation
from phrase_gym.server.practice_views import (
    PracticeConflictError,
    choose,
    load_view,
    practice_card,
    require_view,
    view_phrase,
    view_sentence,
)
from phrase_gym.server.scheduling import learning_day
from phrase_gym.server.storage import Database

# Enough retained choices for a client's exact retries; older operation IDs are forgotten.
MAX_VIEW_OPERATIONS = 8


class ViewActions:
    def __init__(
        self,
        database: Database,
        clock: Callable[[], datetime] | None = None,
        rng: random.Random | None = None,
    ):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))
        self.rng = rng or random.Random()  # noqa: S311

    def reveal(self, action: ViewAction) -> PracticeCard:
        now = self.clock()
        with self.database.write() as connection:
            view = require_view(connection, learning_day(connection, now), action)
            connection.execute(
                "UPDATE current_view SET revealed=1 WHERE language=?",
                (view.language,),
            )
            view = load_view(connection, view.language) or view
            return practice_card(connection, view, view_phrase(connection, view), now)

    def hint(self, operation: ViewOperation) -> PracticeCard:
        now = self.clock()
        with self.database.write() as connection:
            view = require_view(connection, learning_day(connection, now), operation)
            phrase = view_phrase(connection, view)
            hints = json.loads(view_sentence(connection, view).hints_json)
            if not hints:
                raise PracticeConflictError("This card has no hints.")
            history = json.loads(view.operations_json)
            prior = history.get(operation.operation_id)
            if prior is not None:
                card = practice_card(connection, view, phrase, now)
                return card.model_copy(update={"hint": hints[prior]})
            choice = choose(self.rng, len(hints), view.hint_index)
            history[operation.operation_id] = choice
            retained = dict(list(history.items())[-MAX_VIEW_OPERATIONS:])
            connection.execute(
                "UPDATE current_view SET hint_index=?, operations_json=? WHERE language=?",
                (choice, json.dumps(retained), view.language),
            )
            view = load_view(connection, view.language) or view
            return practice_card(connection, view, phrase, now)
