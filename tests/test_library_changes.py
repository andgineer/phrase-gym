import shutil
import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.installation import __version__
from phrase_gym.server.app import create_app
from phrase_gym.server.storage import DATABASE_NAME
from tests.phrase_packages import coach_payload, lesson, make_package, phrase, publish
from tests.practice_client import Practice

LIBRARY = "phrase-gym-library"


class Browser:
    """One device's requests, each naming the last mark that device heard."""

    def __init__(self, client: TestClient, name: str):
        self.client = client
        self.name = name
        self.known = ""

    def hears_of_others(self, method: str = "GET", path: str = "/api/health", **options) -> bool:
        headers = {"phrase-gym-browser": self.name, LIBRARY: self.known}
        response = self.client.request(method, path, headers=headers, **options)
        assert response.status_code < 500, response.text
        assert response.headers["phrase-gym-version"] == __version__
        self.known = response.headers[LIBRARY]
        return "phrase-gym-changed-elsewhere" in response.headers


@pytest.fixture
def practice(client: TestClient) -> Practice:
    lessons = [
        lesson("one", "One", [phrase(1), phrase(2), phrase(3)]),
        lesson("two", "Two", [phrase(4)]),
    ]
    publish(client, make_package(lessons=lessons))
    return Practice(client)


@pytest.fixture
def phone(client: TestClient, practice: Practice) -> Browser:
    phone = Browser(client, "phone")
    assert phone.hears_of_others()
    assert not phone.hears_of_others()
    return phone


def _settings(client: TestClient, practice: Practice) -> None:
    client.patch("/api/settings", json={"daily_new_limit": 2}).raise_for_status()


def _import(client: TestClient, practice: Practice) -> None:
    package = make_package(
        package_id="more", source_id="more", lessons=[lesson("x", "X", [phrase(9)])]
    )
    publish(client, package)


def _move(client: TestClient, practice: Practice) -> None:
    [row] = practice.rows("SELECT id FROM phrases ORDER BY position, id LIMIT 1")
    lessons = client.get("/api/lessons/destinations", params={"language": "en"}).json()
    current = client.get(f"/api/phrases/{row['id']}").json()["lesson_id"]
    target = next(item["id"] for item in lessons if item["id"] != current)
    client.patch(f"/api/phrases/{row['id']}/lesson", json={"lesson_id": target}).raise_for_status()


def _deletion(client: TestClient, practice: Practice) -> None:
    [row] = practice.rows("SELECT id FROM phrases LIMIT 1")
    client.delete(f"/api/phrases/{row['id']}").raise_for_status()


def _language(client: TestClient, practice: Practice) -> None:
    client.post("/api/languages/sr/show").raise_for_status()


def _coach_request(client: TestClient, practice: Practice) -> None:
    client.post("/api/coach/requests", json=coach_payload("by and large")).raise_for_status()


def _practice(client: TestClient, practice: Practice) -> None:
    practice.rate(practice.reach_recall(), "got_it")


@pytest.mark.parametrize(
    "change",
    [_settings, _import, _move, _deletion, _language, _coach_request, _practice],
)
def test_a_change_made_elsewhere_is_told_once_on_the_next_answer(
    client: TestClient,
    practice: Practice,
    phone: Browser,
    change: Callable[[TestClient, Practice], None],
) -> None:
    change(client, practice)
    assert phone.hears_of_others()
    assert not phone.hears_of_others()


def test_a_browser_is_not_told_of_its_own_writes_but_others_are(
    client: TestClient, phone: Browser
) -> None:
    laptop = Browser(client, "laptop")
    laptop.hears_of_others()
    before = phone.known
    for limit in (3, 4):
        assert not phone.hears_of_others("PATCH", "/api/settings", json={"daily_new_limit": limit})
    assert phone.known != before
    assert not phone.hears_of_others()
    assert laptop.hears_of_others()


def test_an_own_write_after_a_change_elsewhere_still_tells_of_it(
    client: TestClient, practice: Practice, phone: Browser
) -> None:
    _settings(client, practice)
    assert phone.hears_of_others("PATCH", "/api/settings", json={"daily_due_limit": 9})
    # Two overlapping requests both name the mark known before the change.
    known = phone.known
    assert not phone.hears_of_others("PATCH", "/api/settings", json={"daily_due_limit": 8})
    _settings(client, practice)
    phone.known = known
    assert phone.hears_of_others("PATCH", "/api/settings", json={"daily_due_limit": 7})


def test_reads_and_refused_or_repeated_writes_change_no_mark(
    client: TestClient, practice: Practice, phone: Browser
) -> None:
    practice.reveal(practice.card())
    phone.hears_of_others()
    known = phone.known
    client.get("/api/phrases", params={"language": "en"}).raise_for_status()
    assert client.patch("/api/settings", json={"daily_new_limit": -1}).status_code == 422
    assert client.post("/api/imports/coach/next").json() is None
    client.post("/api/languages/en/show").raise_for_status()
    assert not phone.hears_of_others()
    assert phone.known == known


def test_a_restart_keeps_the_mark(client: TestClient, phone: Browser) -> None:
    with TestClient(create_app()) as restarted:
        phone.client = restarted
        known = phone.known
        assert not phone.hears_of_others()
        assert phone.known == known


def _copy(database: Path, target: Path) -> None:
    with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)


def test_a_restored_library_looks_changed_even_to_the_browser_that_wrote_last(
    client: TestClient, practice: Practice, phone: Browser, tmp_path: Path
) -> None:
    data_dir = practice.database.data_dir
    backup = tmp_path / "backup.sqlite3"
    _copy(practice.database.path, backup)
    assert not phone.hears_of_others("PATCH", "/api/settings", json={"daily_new_limit": 4})
    for suffix in ("", "-wal", "-shm"):
        (data_dir / f"{DATABASE_NAME}{suffix}").unlink(missing_ok=True)
    shutil.copyfile(backup, data_dir / DATABASE_NAME)
    with TestClient(create_app()) as restored:
        phone.client = restored
        assert phone.hears_of_others()
        assert not phone.hears_of_others()


def test_a_library_from_an_earlier_release_gets_its_first_mark_at_startup(
    practice: Practice, phone: Browser
) -> None:
    with closing(sqlite3.connect(practice.database.path)) as connection:
        connection.execute("DELETE FROM meta WHERE key='library_changes'")
        connection.commit()
    with TestClient(create_app()) as upgraded:
        phone.client = upgraded
        assert phone.hears_of_others()
        assert not phone.hears_of_others()


def test_a_browser_far_behind_hears_of_a_change(client: TestClient, phone: Browser) -> None:
    known = phone.known
    for turn in range(60):
        phone.hears_of_others("PATCH", "/api/settings", json={"daily_new_limit": turn % 5 + 1})
    phone.known = known
    assert phone.hears_of_others()


def test_client_files_carry_no_library_mark(client: TestClient) -> None:
    assert LIBRARY not in client.get("/").headers
