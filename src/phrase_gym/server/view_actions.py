from collections.abc import Callable
from datetime import UTC, datetime

from phrase_gym.server.practice_contracts import PracticeCard, ViewAction
from phrase_gym.server.practice_views import (
    load_view,
    practice_card,
    require_view,
    view_phrase,
)
from phrase_gym.server.scheduling import learning_day, learning_zone
from phrase_gym.server.storage import Database


class ViewActions:
    def __init__(self, database: Database, clock: Callable[[], datetime] | None = None):
        self.database = database
        self.clock = clock or (lambda: datetime.now(UTC))

    def reveal(self, action: ViewAction) -> PracticeCard:
        now = self.clock()
        with self.database.write() as connection:
            zone = learning_zone(connection)
            view = require_view(connection, learning_day(zone, now), action)
            connection.execute(
                "UPDATE current_view SET revealed=1 WHERE language=?",
                (view.language,),
            )
            view = load_view(connection, view.language) or view
            return practice_card(connection, view, view_phrase(connection, view), now, zone)
