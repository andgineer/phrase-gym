import json

from fastapi.testclient import TestClient

from phrase_gym.server.coach_requests import request_id
from tests.phrase_packages import coach_payload, submit_coach

TYPED = "fom"


def claimed(client: TestClient, text: str = TYPED) -> str:
    package_id = submit_coach(client, text).json()["request_id"]
    assert client.post("/api/imports/coach/next").json()["package_id"] == package_id
    return package_id


def fail(client: TestClient, package_id: str, error: str, retry_helps: bool) -> None:
    response = client.post(
        f"/api/imports/{package_id}/failure", json={"error": error, "retry_helps": retry_helps}
    )
    assert response.status_code == 200


def inbox(client: TestClient) -> list[dict[str, object]]:
    return client.get("/api/coach/inbox").json()["items"]


def notices(client: TestClient) -> list[str]:
    return [
        notice["label"]
        for notice in client.get("/api/practice/facts?language=en").json()["notices"]
    ]


REASON = "“fom” could be several English words, such as from or form."


def test_a_rejection_shows_original_language_reason_and_stays_out_of_practice(
    client: TestClient,
) -> None:
    package_id = claimed(client)
    fail(client, package_id, REASON, retry_helps=False)
    assert inbox(client) == [
        {
            "request_id": package_id,
            "text": TYPED,
            "learning_language": "en",
            "outcome": "rejected",
            "reason": REASON,
            "correction": None,
            "needs_lesson": False,
        }
    ]
    assert notices(client) == []
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 0


def test_repeating_rejected_text_returns_its_result_without_restarting_work(
    client: TestClient,
) -> None:
    package_id = claimed(client)
    fail(client, package_id, REASON, retry_helps=False)
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 200
    assert inbox(client) == []
    again = submit_coach(client, f"  {TYPED.upper()} ").json()
    assert {key: value for key, value in again.items() if key != "lesson_id"} == {
        "request_id": package_id,
        "outcome": "rejected",
    }
    assert client.post("/api/imports/coach/next").json() is None
    assert [item["reason"] for item in inbox(client)] == [REASON]
    retry = client.post(f"/api/coach/requests/{package_id}/retry")
    assert retry.status_code == 409


def test_dismissal_persists_and_keeps_the_recorded_result(client: TestClient) -> None:
    package_id = claimed(client)
    fail(client, package_id, REASON, retry_helps=False)
    client.post(f"/api/coach/requests/{package_id}/dismiss")
    assert inbox(client) == []
    status = client.get(f"/api/imports/{package_id}").json()
    assert (status["status"], status["error"]) == ("error", REASON)
    assert client.post("/api/imports/coach/next").json() is None
    assert client.post("/api/coach/requests/unknown/dismiss").status_code == 404


def test_a_service_failure_is_retryable_and_announced_in_practice(client: TestClient) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: Not logged into Antigravity — run: agy login", True)
    [item] = inbox(client)
    assert (item["outcome"], item["reason"]) == (
        "failed",
        "Gemini: Not logged into Antigravity — run: agy login",
    )
    assert notices(client) == ["by and large"]
    retried = client.post(f"/api/coach/requests/{package_id}/retry").json()
    assert {key: value for key, value in retried.items() if key != "lesson_id"} == {
        "request_id": package_id,
        "outcome": "saved",
    }
    assert (inbox(client), notices(client)) == ([], [])
    assert client.post("/api/imports/coach/next").json()["package_id"] == package_id
    assert client.post("/api/coach/requests/unknown/retry").status_code == 404


def test_resubmitting_after_a_service_failure_retries_it_and_clears_the_notice(
    client: TestClient,
) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    again = submit_coach(client, "by and large").json()
    assert {key: value for key, value in again.items() if key != "lesson_id"} == {
        "request_id": package_id,
        "outcome": "saved",
    }
    assert (inbox(client), notices(client)) == ([], [])


def test_dismissing_a_failure_in_coach_also_clears_its_practice_notice(client: TestClient) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    client.post(f"/api/coach/requests/{package_id}/dismiss")
    assert (inbox(client), notices(client)) == ([], [])


def test_submissions_capture_the_page_language_and_the_native_language(
    client: TestClient,
) -> None:
    assert "learning_language" not in client.get("/api/settings").json()
    submitted = coach_payload("by and large")
    package_id = client.post("/api/coach/requests", json=submitted).json()["request_id"]
    # English requests keep the identity they had before the language was recorded.
    assert package_id == request_id("by and large", "en")
    assert request_id("by and large", "de") != package_id
    with client.app.state.database.read() as connection:
        payload = connection.execute(
            "SELECT payload FROM imports WHERE package_id=?", (package_id,)
        ).fetchone()[0]
    snapshot = {"learning_language": "en", "native_language": "ru", "translation": False}
    assert json.loads(payload) == {"text": "by and large", **snapshot}
    assert client.post("/api/imports/coach/next").json() == {
        "package_id": package_id,
        "text": "by and large",
        **snapshot,
        "provider": "autodetect",
        "speech_backend": "auto",
    }


def test_coach_reads_the_provider_chosen_in_settings_when_it_claims_work(
    client: TestClient,
) -> None:
    submit_coach(client, "on the fence")
    settings = client.get("/api/settings").json()
    assert settings["coach_provider"] == "autodetect"
    saved = client.put("/api/settings", json=settings | {"coach_provider": "claude"})
    assert saved.json()["coach_provider"] == "claude"
    assert client.post("/api/imports/coach/next").json()["provider"] == "claude"
    refused = client.put("/api/settings", json=settings | {"coach_provider": "paid-api"})
    assert refused.status_code == 422


def test_a_submission_must_name_a_supported_learning_language(client: TestClient) -> None:
    payload = coach_payload("Tisch")
    payload.pop("learning_language")
    for request in (payload, payload | {"learning_language": "xx"}):
        response = client.post("/api/coach/requests", json=request)
        assert response.status_code == 422
    assert client.post("/api/imports/coach/next").json() is None
