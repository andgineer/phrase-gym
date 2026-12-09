import sqlite3

from phrase_gym.contracts.languages import LANGUAGE_NAMES, LEARNING_LANGUAGES, LearningLanguage
from phrase_gym.server.coach_requests import PENDING
from phrase_gym.server.contracts import LanguageLine, LanguageUse
from phrase_gym.server.settings_store import read_shown_languages, write_shown_languages
from phrase_gym.server.storage import Database


class LanguageLineError(ValueError):
    pass


def _phrase_counts(connection: sqlite3.Connection) -> dict[str, int]:
    return dict(
        connection.execute("SELECT language, COUNT(*) FROM phrases GROUP BY language").fetchall(),
    )


def _waiting_requests(connection: sqlite3.Connection) -> dict[str, int]:
    return dict(
        connection.execute(
            "SELECT COALESCE(json_extract(payload, '$.learning_language'), 'en'), COUNT(*) "
            "FROM imports WHERE kind='coach' AND status IN (?, ?) GROUP BY 1",
            PENDING,
        ).fetchall(),
    )


def _line(connection: sqlite3.Connection) -> LanguageLine:
    counts = _phrase_counts(connection)
    waiting = _waiting_requests(connection)
    return LanguageLine(
        shown=read_shown_languages(connection),
        languages=[
            LanguageUse(
                language=language,
                name=LANGUAGE_NAMES[language],
                phrase_count=counts.get(language, 0),
                waiting_requests=waiting.get(language, 0),
            )
            for language in LEARNING_LANGUAGES
        ],
    )


def _without(connection: sqlite3.Connection, language: LearningLanguage) -> list[LearningLanguage]:
    remaining = [item for item in read_shown_languages(connection) if item != language]
    if not remaining:
        raise LanguageLineError(
            f"{LANGUAGE_NAMES[language]} is the only shown language; add another one first.",
        )
    return remaining


def _forget_language(connection: sqlite3.Connection, language: LearningLanguage) -> None:
    lessons = [
        row[0]
        for row in connection.execute(
            "SELECT lesson_id FROM lesson_languages WHERE language=?",
            (language,),
        )
    ]
    connection.execute("DELETE FROM lesson_languages WHERE language=?", (language,))
    # A lesson shared with another language stays for that language.
    connection.executemany(
        "DELETE FROM lessons WHERE id=? "
        "AND NOT EXISTS (SELECT 1 FROM lesson_languages WHERE lesson_id=lessons.id) "
        "AND NOT EXISTS (SELECT 1 FROM phrases WHERE lesson_id=lessons.id)",
        [(lesson,) for lesson in lessons],
    )
    connection.execute(
        "UPDATE current_view SET lesson_id=NULL "
        "WHERE lesson_id IS NOT NULL AND lesson_id NOT IN (SELECT id FROM lessons)",
    )
    connection.execute("DELETE FROM current_view WHERE language=?", (language,))
    connection.execute("DELETE FROM extra_targets WHERE language=?", (language,))


class LanguageLineService:
    def __init__(self, database: Database):
        self.database = database

    def line(self) -> LanguageLine:
        with self.database.read() as connection:
            return _line(connection)

    def show(self, language: LearningLanguage) -> LanguageLine:
        with self.database.write() as connection:
            shown = read_shown_languages(connection)
            if language not in shown:
                write_shown_languages(connection, [*shown, language])
            return _line(connection)

    def hide(self, language: LearningLanguage) -> LanguageLine:
        with self.database.write() as connection:
            write_shown_languages(connection, _without(connection, language))
            return _line(connection)

    def delete(self, language: LearningLanguage) -> LanguageLine:
        """Removes an empty language's lessons and practice state; practice_log facts stay."""
        with self.database.write() as connection:
            count = _phrase_counts(connection).get(language, 0)
            if count:
                noun = "phrase" if count == 1 else "phrases"
                raise LanguageLineError(
                    f"{LANGUAGE_NAMES[language]} has {count} {noun}. "
                    "Hide it to keep them, or delete its phrases first.",
                )
            # Coach would publish into, or fail on, the lessons deletion removes.
            waiting = _waiting_requests(connection).get(language, 0)
            if waiting:
                noun = "request is" if waiting == 1 else "requests are"
                raise LanguageLineError(
                    f"{waiting} Coach {noun} still waiting in {LANGUAGE_NAMES[language]}. "
                    "Let Coach finish first, or hide the language instead.",
                )
            write_shown_languages(connection, _without(connection, language))
            _forget_language(connection, language)
            return _line(connection)
