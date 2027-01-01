import json

from fastapi.testclient import TestClient

from tests.phrase_packages import (
    coach_card,
    coach_payload,
    coach_references,
    fresh_request_id,
    submit_coach,
)

TYPED = "fom"
REASON = "“fom” could be several English words, such as from or form."


def claimed(client: TestClient, text: str = TYPED) -> str:
    package_id = submit_coach(client, text).json()["request_id"]
    assert client.post("/api/imports/coach/next").json()["package_id"] == package_id
    return package_id


def fail(client: TestClient, package_id: str, error: str, retry_helps: bool) -> dict[str, object]:
    response = client.post(
        f"/api/imports/{package_id}/failure", json={"error": error, "retry_helps": retry_helps}
    )
    assert response.status_code == 200, response.text
    return response.json()


def publish(client: TestClient, package_id: str) -> int:
    return client.post(
        f"/api/imports/{package_id}/result",
        json={
            "result_id": package_id,
            "phrase": coach_card(package_id),
            "references": coach_references(),
        },
    ).status_code


def inbox(client: TestClient) -> list[dict[str, object]]:
    return client.get("/api/coach/inbox").json()["items"]


def notices(client: TestClient) -> list[str]:
    return [
        notice["label"]
        for notice in client.get("/api/practice/facts?language=en").json()["notices"]
    ]


def stored_requests(client: TestClient) -> list[str]:
    with client.app.state.database.read() as connection:
        return [row[0] for row in connection.execute("SELECT package_id FROM imports")]


def test_a_rejection_shows_original_language_reason_and_stays_out_of_practice(
    client: TestClient,
) -> None:
    package_id = claimed(client)
    status = fail(client, package_id, REASON, retry_helps=False)
    assert status == {
        "package_id": package_id,
        "status": "error",
        "error": REASON,
        "added_count": None,
    }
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
    assert stored_requests(client) == []
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 0
    # A rejection repeated after a lost response is acknowledged; another answer is refused.
    assert fail(client, package_id, REASON, retry_helps=False) == status
    response = client.post(f"/api/imports/{package_id}/failure", json={"error": "Other"})
    assert response.status_code == 409
    assert publish(client, package_id) == 409
    assert [item["reason"] for item in inbox(client)] == [REASON]


def test_rejected_text_sent_again_is_prepared_afresh(client: TestClient) -> None:
    package_id = claimed(client)
    fail(client, package_id, REASON, retry_helps=False)
    again = submit_coach(client, f"  {TYPED.upper()} ").json()["request_id"]
    assert again != package_id
    assert client.post("/api/imports/coach/next").json()["package_id"] == again
    assert [item["request_id"] for item in inbox(client)] == [package_id]
    assert client.post(f"/api/coach/requests/{package_id}/retry").status_code == 404


def test_dismissal_removes_the_notice_everywhere(client: TestClient) -> None:
    package_id = claimed(client)
    fail(client, package_id, REASON, retry_helps=False)
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 200
    assert inbox(client) == []
    assert client.get(f"/api/imports/{package_id}").status_code == 404
    assert client.post("/api/imports/coach/next").json() is None
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 404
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
    assert retried["request_id"] == package_id
    assert (inbox(client), notices(client)) == ([], [])
    assert client.post("/api/imports/coach/next").json()["package_id"] == package_id
    assert client.post("/api/coach/requests/unknown/retry").status_code == 404


def test_closing_the_practice_notice_keeps_the_coach_retry(client: TestClient) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    client.delete(f"/api/imports/{package_id}/notice").raise_for_status()
    assert notices(client) == []
    assert [item["outcome"] for item in inbox(client)] == ["failed"]
    assert client.post(f"/api/coach/requests/{package_id}/retry").status_code == 200


def test_sending_the_same_text_after_a_failure_starts_a_new_request(client: TestClient) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    again = submit_coach(client, "by and large").json()["request_id"]
    assert again != package_id
    assert [item["request_id"] for item in inbox(client)] == [package_id]
    assert sorted(stored_requests(client)) == sorted([package_id, again])


def test_dismissing_a_failure_discards_the_request_and_ignores_its_late_answers(
    client: TestClient,
) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 200
    assert (inbox(client), notices(client), stored_requests(client)) == ([], [], [])
    assert publish(client, package_id) == 404
    assert client.post(f"/api/imports/{package_id}/failure", json={"error": "x"}).status_code == 404
    assert client.post(f"/api/coach/requests/{package_id}/retry").status_code == 404
    assert (inbox(client), stored_requests(client)) == ([], [])
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 0


def test_waiting_work_cannot_be_dismissed(client: TestClient) -> None:
    package_id = submit_coach(client, "by and large").json()["request_id"]
    assert client.post(f"/api/coach/requests/{package_id}/dismiss").status_code == 409
    assert stored_requests(client) == [package_id]


def test_a_late_failure_after_publication_changes_nothing(client: TestClient) -> None:
    package_id = claimed(client, "strongly believe")
    assert publish(client, package_id) == 200
    response = client.post(f"/api/imports/{package_id}/failure", json={"error": "timed out"})
    assert response.status_code == 409
    assert (inbox(client), notices(client), stored_requests(client)) == ([], [], [])
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 1


def test_a_resend_to_another_lesson_replaces_the_failed_request(client: TestClient) -> None:
    package_id = claimed(client, "by and large")
    fail(client, package_id, "Gemini: agent timed out", True)
    other = claimed(client, "keep going")
    payload = coach_payload("by and large") | {
        "destination": {"kind": "new", "name": "Elsewhere"},
        "replaces": package_id,
    }
    sent = client.post("/api/coach/requests", json=payload).json()
    assert (inbox(client), notices(client)) == ([], [])
    assert sorted(stored_requests(client)) == sorted([other, sent["request_id"]])
    # Only a failed request is replaced; waiting work and unknown IDs are left alone.
    for replaces in (other, "unknown"):
        payload = coach_payload("on the fence") | {"replaces": replaces}
        client.post("/api/coach/requests", json=payload).raise_for_status()
    assert other in stored_requests(client)


def test_submissions_capture_the_page_language_and_the_native_language(
    client: TestClient,
) -> None:
    assert "learning_language" not in client.get("/api/settings").json()
    submitted = coach_payload("by and large")
    package_id = client.post("/api/coach/requests", json=submitted).json()["request_id"]
    assert package_id == submitted["request_id"]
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
    saved = client.patch("/api/settings", json=settings | {"coach_provider": "claude"})
    assert saved.json()["coach_provider"] == "claude"
    assert client.post("/api/imports/coach/next").json()["provider"] == "claude"
    refused = client.patch("/api/settings", json=settings | {"coach_provider": "paid-api"})
    assert refused.status_code == 422


def test_a_submission_must_name_a_supported_learning_language(client: TestClient) -> None:
    payload = coach_payload("Tisch")
    payload.pop("learning_language")
    for request in (payload, payload | {"learning_language": "xx"}):
        response = client.post("/api/coach/requests", json=request)
        assert response.status_code == 422
    assert client.post("/api/imports/coach/next").json() is None
    assert fresh_request_id() != fresh_request_id()
