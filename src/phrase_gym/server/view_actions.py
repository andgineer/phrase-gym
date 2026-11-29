import json
import random
from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.contracts.import_contracts import Cue
from phrase_gym.server.practice_contracts import PracticeCard, ViewAction, ViewOperation
from phrase_gym.server.practice_views import (
    PracticeConflictError,
    choose,
    load_view,
    practice_card,
    require_view,
    view_phrase,
)
from phrase_gym.server.scheduling import learning_day
from phrase_gym.server.storage import Database

# Enough retained choices for a client's exact retries; older operation IDs are forgotten.
MAX_VIEW_OPERATIONS = 8
CHOICES = {"cue": "cue_index", "hint": "hint_index"}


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

    def new_cue(self, operation: ViewOperation) -> PracticeCard:
        return self._choose(operation, "cue")

    def hint(self, operation: ViewOperation) -> PracticeCard:
        return self._choose(operation, "hint")

    def _choose(self, operation: ViewOperation, kind: str) -> PracticeCard:
        column = CHOICES[kind]
        now = self.clock()
        with self.database.write() as connection:
            view = require_view(connection, learning_day(connection, now), operation)
            phrase = view_phrase(connection, view)
            values = json.loads(phrase.cues_json if kind == "cue" else phrase.hints_json)
            if not values:
                raise PracticeConflictError("This card has no hints.")
            history = json.loads(view.operations_json)
            prior = history.get(operation.operation_id)
            if prior is not None:
                if prior["kind"] != kind:
                    raise PracticeConflictError("This operation ID was used for another action")
                card = practice_card(connection, view, phrase, now)
                chosen = values[prior["choice"]]
                update = {"cue": Cue(**chosen)} if kind == "cue" else {"hint": chosen}
                return card.model_copy(update=update)
            choice = choose(
                self.rng,
                len(values),
                view.cue_index if kind == "cue" else view.hint_index,
            )
            history[operation.operation_id] = {"kind": kind, "choice": choice}
            retained = dict(list(history.items())[-MAX_VIEW_OPERATIONS:])
            connection.execute(
                f"UPDATE current_view SET {column}=?, operations_json=? "  # noqa: S608
                "WHERE language=?",
                (choice, json.dumps(retained), view.language),
            )
            if kind == "cue":
                connection.execute(
                    "UPDATE phrases SET last_cue=? WHERE id=?",
                    (choice, phrase.id),
                )
            view = load_view(connection, view.language) or view
            return practice_card(connection, view, phrase, now)
