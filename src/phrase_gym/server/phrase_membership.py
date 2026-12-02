from phrase_gym.server.lesson_membership import require_lesson
from phrase_gym.server.storage import Database


class PhraseMembership:
    def __init__(self, database: Database):
        self.database = database

    def move(self, phrase_id: str, lesson_id: str) -> bool:
        with self.database.write() as connection:
            phrase = connection.execute(
                "SELECT language FROM phrases WHERE id=?",
                (phrase_id,),
            ).fetchone()
            if phrase is None:
                return False
            require_lesson(connection, lesson_id, phrase["language"])
            connection.execute(
                "UPDATE phrases SET lesson_id=? WHERE id=?",
                (lesson_id, phrase_id),
            )
        return True
