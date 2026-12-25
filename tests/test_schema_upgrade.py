import sqlite3
import stat
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.contracts.search_terms import search_key
from phrase_gym.server import schema_upgrade, storage
from phrase_gym.server.current_practice import CurrentPractice
from phrase_gym.server.library import LibraryService
from phrase_gym.server.schema_upgrade import STEPS, statements
from phrase_gym.server.settings_store import read_settings
from phrase_gym.server.storage import Database
from tests.phrase_packages import Package, publish

NEXT = max(STEPS) + 1
CURRENT = str(max(STEPS))


def version(connection: sqlite3.Connection) -> str:
    return connection.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]


def table_names(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}


def learner_rows(connection: sqlite3.Connection) -> list[tuple[object, ...]]:
    return [
        tuple(row)
        for table in ("phrases", "sentences")
        for row in connection.execute(f"SELECT id FROM {table} ORDER BY id")
    ]


def next_release(monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    """Pretend a later release added one more schema step."""
    monkeypatch.setitem(STEPS, NEXT, script)
    for module in (schema_upgrade, storage):
        monkeypatch.setattr(module, "SCHEMA_VERSION", str(NEXT))
    monkeypatch.setattr(storage, "UPGRADABLE_VERSIONS", {CURRENT, str(NEXT)})


def test_a_later_step_upgrades_the_library_after_saving_a_copy(
    client: TestClient,
    package: Package,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    publish(client, package)
    with Database(tmp_path).read() as connection:
        before = learner_rows(connection)
    capsys.readouterr()
    next_release(monkeypatch, "CREATE TABLE later_feature (id TEXT);")
    with Database(tmp_path).read() as connection:
        assert version(connection) == str(NEXT)
        assert "later_feature" in table_names(connection)
        assert learner_rows(connection) == before
    [backup] = tmp_path.glob(f"phrase-gym-schema-{CURRENT}-*.sqlite3")
    assert capsys.readouterr().out == (
        f"Upgraded the Phrase Gym database from schema {CURRENT} to {NEXT}; "
        f"the previous version is saved as {backup}\n"
    )
    if sys.platform != "win32":
        # Windows files have no owner-only permission bits; the server targets macOS and Linux.
        assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert not list(tmp_path.glob("phrase-gym-schema-*.sqlite3-*"))
    with closing(sqlite3.connect(backup)) as copy:
        assert version(copy) == CURRENT
        assert learner_rows(copy) == before
        assert "later_feature" not in table_names(copy)
    Database(tmp_path)
    assert len(list(tmp_path.glob("phrase-gym-schema-*.sqlite3"))) == 1
    assert capsys.readouterr().out == ""


def library_at(directory: Path, last_step: int, rows: str) -> None:
    """A library exactly as the application wrote it when this step was the newest."""
    directory.mkdir()
    with closing(sqlite3.connect(directory / "phrase-gym.sqlite3")) as connection:
        for step in range(min(STEPS), last_step + 1):
            connection.executescript(STEPS[step])
        connection.execute("INSERT INTO meta VALUES ('schema_version', ?)", (str(last_step),))
        connection.executescript(rows)
        connection.commit()


FIRST_BANK = """
INSERT INTO lessons VALUES ('lesson-1', 'src', 'unit', 'Au café', 'पानी course', ' au cafe ',
  '2026-12-25T10:00:00+00:00', 0);
INSERT INTO lesson_languages VALUES ('lesson-1', 'en');
INSERT INTO phrases (id, lesson_id, source_id, item_id, source_label, language, target,
  explanation, contexts_json, search_primary, search_text, created_at, position)
VALUES ('phrase-1', 'lesson-1', 'src', 'water', 'Course', 'en', 'पानी', 'Plain help.',
  '["at home", "drinks"]', ' प न ', ' प न ', '2026-12-25T10:00:00+00:00', 0);
INSERT INTO sentences VALUES ('sentence-1', 'phrase-1', 0, 'मुझे पानी चाहिए।', '[[5, 9]]',
  'something to drink', NULL, 'Thirsty?', NULL, '["w…", "glass"]', '/tmp/one.wav');
INSERT INTO sentences VALUES ('sentence-2', 'phrase-1', 1, 'पानी ठंडा है।', '[[0, 4]]',
  'from the tap', 'Kitchen', NULL, NULL, '["w…"]', '/tmp/two.wav');
"""


def test_the_first_bank_finds_its_phrases_by_the_current_search_key(tmp_path: Path) -> None:
    library_at(tmp_path / "bank", 16, FIRST_BANK)
    library = LibraryService(Database(tmp_path / "bank"))

    def found(query: str) -> list[str]:
        return [item.id for item in library.phrases("en", query, None, 0, 10).items]

    for query in ("पानी", "ठंडा", "drinks", "plain help", "tap", "kitchen", "thirsty"):
        assert found(query) == ["phrase-1"], query
    assert found("coffee") == []
    with library.database.read() as connection:
        titles = connection.execute("SELECT search_text FROM lessons").fetchone()[0]
    assert titles == " au café पानी course "


OPEN_VIEW = """
UPDATE phrases SET last_sentence_id='sentence-1';
INSERT INTO current_view (language, traversal_id, learning_date, origin, lesson_id, skipped_json,
  phrase_id, sentence_id, view_token, kind, practice, revealed, hint_index, operations_json)
VALUES ('en', 'traversal-1', '2026-12-25', 'daily', NULL, '[]', 'phrase-1', 'sentence-1',
  'token-1', 'new', 0, 0, {hint}, '{{"op": 1}}');
"""


@pytest.mark.parametrize(("hint", "shown"), [("1", "glass"), ("NULL", "w…")])
def test_a_card_left_open_in_the_first_bank_keeps_its_sentence_and_hint(
    tmp_path: Path, hint: str, shown: str
) -> None:
    bank = tmp_path / "bank"
    library_at(bank, 16, FIRST_BANK + OPEN_VIEW.format(hint=hint))
    database = Database(bank)
    now = datetime(2026, 12, 25, 12, tzinfo=UTC)
    card = CurrentPractice(database, lambda: now).read("en").card
    assert card and (card.sentence_id, card.view_token) == ("sentence-1", "token-1")
    assert (card.prompt.text, card.hint) == ("मुझे __________ चाहिए।", shown)


LEARNED = """
UPDATE sentences SET easier_json='[{{"hidden": [[5, 7]], "hints": ["wet"]}}]', last_puzzle=1,
  last_hint='wet' WHERE id='sentence-1';
UPDATE sentences SET last_puzzle=0, last_hint='w…' WHERE id='sentence-2';
INSERT INTO phrases (id, lesson_id, source_id, item_id, source_label, language, target, explanation,
  contexts_json, search_primary, search_text, created_at, position, fsrs_json, due_at, last_review,
  studied_at)
SELECT column1, 'lesson-1', 'src', column1, 'Course', 'en', column1, '', '[]', '', '',
  '2026-12-25T10:00:00+00:00', 1, '{{}}', '2027-01-01T10:00:00+00:00', '2026-12-25T10:00:00+00:00',
  '2026-12-25T10:00:00+00:00' FROM (VALUES ('missed'), ('recalled'));
INSERT INTO practice_log SELECT column1, column2, 't', 't', 'l', 'en', column3, '2026-12-25',
  'daily', 'recall', column4, column5 FROM (VALUES
  ('a', 'missed', '2026-12-24T10', 'easy', 1), ('b', 'missed', '2026-12-25T10', 'not_yet', 1),
  ('c', 'missed', '2026-12-25T11', 'easy', 0), ('d', 'recalled', '2026-12-25T10', 'effort', 1));
INSERT INTO current_view (language, traversal_id, learning_date, origin, skipped_json, phrase_id,
  sentence_id, view_token, kind, practice, revealed, puzzle_index, hint_index)
VALUES ('en', 'traversal-1', '2026-12-25', 'daily', '[]', 'phrase-1', 'sentence-1', 'token-1',
  'new', 0, 0, {puzzle}, 0);
"""


@pytest.mark.parametrize(
    ("puzzle", "stage", "text"),
    [("1", "reconstruct", "मुझे _नी चाहिए।"), ("0", "recall", "मुझे __________ चाहिए।")],
)
def test_a_bank_from_before_the_learning_steps_continues_where_it_was(
    tmp_path: Path, puzzle: str, stage: str, text: str
) -> None:
    bank = tmp_path / "bank"
    library_at(bank, 16, FIRST_BANK)
    with closing(sqlite3.connect(bank / "phrase-gym.sqlite3")) as connection:
        connection.create_function("search_key", -1, search_key)
        for step in (17, 18):
            connection.executescript(STEPS[step])
        connection.executescript(LEARNED.format(puzzle=puzzle))
        connection.execute("UPDATE meta SET value='18' WHERE key='schema_version'")
        connection.commit()
        scheduled = connection.execute("SELECT id, fsrs_json, due_at FROM phrases").fetchall()
    database = Database(bank)
    now = datetime(2026, 12, 25, 12, tzinfo=UTC)
    card = CurrentPractice(database, lambda: now).read("en").card
    assert card and (card.view_token, card.stage, card.prompt.text) == ("token-1", stage, text)
    with database.read() as connection:
        after = connection.execute("SELECT id, fsrs_json, due_at FROM phrases").fetchall()
        assert [tuple(row) for row in after] == scheduled
        steps = connection.execute("SELECT id, next_stage, misses FROM phrases").fetchall()
        assert {row[0]: tuple(row)[1:] for row in steps} == {
            "phrase-1": ("discover", 0),
            "missed": ("reconstruct", 1),
            "recalled": ("recall", 0),
        }
        shown = connection.execute("SELECT last_easier_puzzle, last_easier_hint FROM sentences")
        assert [tuple(row) for row in shown.fetchall()] == [(1, "wet"), (None, None)]
        assert connection.execute("SELECT COUNT(*) FROM practice_log").fetchone()[0] == 4


def test_failed_upgrade_step_leaves_the_database_at_its_old_version(
    client: TestClient, package: Package, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(client, package)
    with Database(tmp_path).read() as connection:
        before = learner_rows(connection)
    next_release(
        monkeypatch,
        "CREATE TABLE later_feature (id TEXT);"
        "INSERT INTO import_notices VALUES ('missing-column');",
    )
    with pytest.raises(sqlite3.OperationalError):
        Database(tmp_path)
    monkeypatch.undo()
    with Database(tmp_path).read() as connection:
        assert version(connection) == CURRENT
        assert "later_feature" not in table_names(connection)
        assert learner_rows(connection) == before


def test_fresh_database_is_built_from_every_step_without_a_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with Database(tmp_path / "fresh").read() as connection:
        assert version(connection) == schema_upgrade.SCHEMA_VERSION
        assert {"imports", "phrases", "sentences", "import_notices"} <= table_names(connection)
        settings = read_settings(connection)
        assert (settings.daily_due_limit, settings.daily_new_limit) == (20, 5)
        assert (settings.native_language, settings.learning_timezone) == ("ru", "Europe/Belgrade")
    assert not list((tmp_path / "fresh").glob("phrase-gym-schema-*"))
    assert capsys.readouterr().out == ""


def test_statements_keep_semicolons_inside_literals() -> None:
    script = "INSERT INTO t VALUES ('a;b');\n\nCREATE TABLE u (x);\n"
    assert [part.strip() for part in statements(script)] == [
        "INSERT INTO t VALUES ('a;b');",
        "CREATE TABLE u (x);",
    ]
