from fastapi.testclient import TestClient

from tests.phrase_packages import request_status, submit_coach

TYPED = "by and large"


def fail_preparation(client: TestClient, error: str) -> str:
    work = client.post("/api/imports/coach/next").json()
    client.post(f"/api/imports/{work['package_id']}/failure", json={"error": error})
    return work["package_id"]


def notices(client: TestClient) -> list[dict[str, str]]:
    return client.get("/api/practice/facts?language=en").json()["notices"]


def test_failure_notice_arrives_with_practice_facts_until_dismissed(client: TestClient) -> None:
    assert notices(client) == []
    package_id = submit_coach(client, TYPED).json()["request_id"]
    assert notices(client) == []
    fail_preparation(client, "Codex is not logged in")
    assert notices(client) == [
        {
            "package_id": package_id,
            "kind": "coach",
            "label": TYPED,
            "error": "Codex is not logged in",
            "retry_helps": True,
        }
    ]
    assert client.delete(f"/api/imports/{package_id}/notice").status_code == 200
    assert notices(client) == []
    client.post(f"/api/imports/{package_id}/failure", json={"error": "Codex is not logged in"})
    assert notices(client) == []
    status = request_status(client, package_id)
    assert (status["status"], status["error"]) == ("error", "Codex is not logged in")


def test_a_coach_retry_clears_the_notice_and_a_new_failure_shows_again(client: TestClient) -> None:
    submit_coach(client, TYPED)
    package_id = fail_preparation(client, "Piper unavailable")
    resent = submit_coach(client, TYPED).json()["request_id"]
    assert resent != package_id
    assert [notice["package_id"] for notice in notices(client)] == [package_id]
    client.post(f"/api/coach/requests/{package_id}/retry").raise_for_status()
    assert request_status(client, package_id) == {
        "package_id": package_id,
        "status": "pending",
        "error": None,
        "added_count": None,
    }
    assert notices(client) == []
    assert fail_preparation(client, "The input is not English") == package_id
    assert [notice["error"] for notice in notices(client)] == ["The input is not English"]


def test_dismissing_an_absent_notice_changes_nothing(client: TestClient) -> None:
    assert client.delete("/api/imports/unknown-package/notice").status_code == 200
    assert notices(client) == []


def test_a_language_decision_stays_in_coach_and_repeating_the_text_starts_afresh(
    client: TestClient,
) -> None:
    package_id = submit_coach(client, TYPED).json()["request_id"]
    client.post("/api/imports/coach/next")
    client.post(
        f"/api/imports/{package_id}/failure",
        json={"error": "No English word or expression was found.", "retry_helps": False},
    )
    assert notices(client) == []
    again = submit_coach(client, TYPED).json()["request_id"]
    assert again != package_id
    assert client.post("/api/imports/coach/next").json()["package_id"] == again
    assert notices(client) == []
