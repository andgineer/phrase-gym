from datetime import timedelta

from fastapi.testclient import TestClient

from tests.phrase_packages import coach_payload, lesson, make_package, phrase, publish
from tests.practice_client import Practice

NEXT_DAY = "2026-10-28T23:00:00+00:00"


def test_counts_stay_valid_until_the_next_day_or_the_next_phrase_falls_due(
    client: TestClient,
) -> None:
    practice = Practice(client)
    publish(client, make_package(lessons=[lesson("one", "One", [phrase(1), phrase(2)])]))
    assert practice.today()["fresh_until"] == practice.facts()["fresh_until"] == NEXT_DAY
    [first, second] = [row["id"] for row in practice.rows("SELECT id FROM phrases")]
    practice.make_due(first, second)
    due_later = (practice.now + timedelta(hours=3)).isoformat()
    with practice.database.write() as connection:
        connection.execute("UPDATE phrases SET due_at=? WHERE id=?", (due_later, second))
    assert practice.today()["fresh_until"] == practice.facts()["fresh_until"] == due_later
    assert practice.today(language="de")["fresh_until"] == NEXT_DAY


def test_unfinished_coach_work_is_counted_until_it_ends(client: TestClient) -> None:
    practice = Practice(client)

    def pending() -> tuple[int, int, int]:
        phrases = client.get("/api/phrases", params={"language": "en"}).json()
        inbox = client.get("/api/coach/inbox").json()
        return practice.today()["coach_pending"], inbox["pending"], phrases["coach_pending"]

    assert pending() == (0, 0, 0)
    client.post("/api/coach/requests", json=coach_payload("by and large")).raise_for_status()
    assert pending() == (1, 1, 1)
    work = client.post("/api/imports/coach/next").json()
    assert pending() == (1, 1, 1)
    failure = {"error": "service down", "retry_helps": True}
    client.post(f"/api/imports/{work['package_id']}/failure", json=failure).raise_for_status()
    assert pending() == (0, 0, 0)
