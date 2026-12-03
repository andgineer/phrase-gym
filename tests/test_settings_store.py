import json
from pathlib import Path

from phrase_gym.server.settings_store import read_settings, write_settings
from phrase_gym.server.storage import Database


def test_missing_settings_read_as_defaults_and_retired_ones_are_ignored(tmp_path: Path) -> None:
    database = Database(tmp_path / "data")
    with database.write() as connection:
        stored = json.loads(connection.execute("SELECT document FROM settings").fetchone()[0])
        assert "return_pace" not in stored
        assert "autoplay_reference_on_reveal" not in stored
        connection.execute(
            "UPDATE settings SET document=?",
            (json.dumps(stored | {"retired_setting": True}),),
        )
    with database.read() as connection:
        settings = read_settings(connection)
    assert settings.return_pace == "balanced"
    assert settings.autoplay_reference_on_reveal is False
    assert settings.daily_due_limit == 20
    assert settings.coach_speech_backend == "auto"


def test_saving_keeps_newer_settings_and_drops_retired_ones(tmp_path: Path) -> None:
    database = Database(tmp_path / "data")
    with database.write() as connection:
        connection.execute("UPDATE settings SET document=json_set(document, '$.retired', 1)")
        changed = read_settings(connection).model_copy(
            update={
                "return_pace": "rarely",
                "daily_new_limit": 3,
                "autoplay_reference_on_reveal": True,
            },
        )
        write_settings(connection, changed)
    with database.read() as connection:
        assert read_settings(connection) == changed
        stored = json.loads(connection.execute("SELECT document FROM settings").fetchone()[0])
    assert stored["return_pace"] == "rarely" and "retired" not in stored
    assert stored["autoplay_reference_on_reveal"] is True


def test_the_coach_provider_defaults_to_autodetect_and_an_unknown_one_reads_as_default(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "data")
    with database.write() as connection:
        assert read_settings(connection).coach_provider == "autodetect"
        write_settings(
            connection, read_settings(connection).model_copy(update={"coach_provider": "codex"})
        )
        assert read_settings(connection).coach_provider == "codex"
        connection.execute(
            "UPDATE settings SET document=json_set(document, '$.coach_provider', 'later-route')"
        )
        assert read_settings(connection).coach_provider == "autodetect"
