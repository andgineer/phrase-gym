import base64
import io
import json
import wave
from typing import Any

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach.piper_speech import PiperSpeech
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.worker import process_once
from phrase_gym.server.app import create_app
from tests.coach_client import ClientCoachApi
from tests.phrase_packages import coach_card, silent_reference, submit_coach
from tests.test_coach_speech_routing import FakePreparer

CORRECTION = {"original": "definately", "corrected": "definitely"}


def other_reference() -> str:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16_000)
        audio.writeframes(b"\0\0" * 8_000)
    return base64.b64encode(buffer.getvalue()).decode()


def result(request_id: str, corrected: bool = False, **changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "result_id": request_id,
        "phrase": coach_card(request_id, text="I definitely agree with you."),
        "reference": silent_reference(),
    }
    if corrected:
        body |= {"correction": CORRECTION, "target": "definitely"}
    return body | changes


def deliver(client: TestClient, request_id: str, body: dict[str, Any]):
    return client.post(f"/api/imports/{request_id}/result", json=body)


def sent(client: TestClient) -> str:
    return submit_coach(client, "definately").json()["request_id"]


VARIANTS = {
    "audio": lambda request_id, corrected: result(
        request_id, corrected, reference=other_reference()
    ),
    "result identity": lambda request_id, corrected: result(
        request_id, corrected, result_id="another-result"
    ),
    "correction": lambda request_id, corrected: result(request_id, not corrected),
}


@pytest.mark.parametrize("corrected", [False, True])
@pytest.mark.parametrize("variant", VARIANTS)
def test_only_the_same_result_is_acknowledged_from_the_live_card(
    client: TestClient, corrected: bool, variant: str
) -> None:
    request_id = sent(client)
    original = result(request_id, corrected)
    first = deliver(client, request_id, original)
    assert first.json()["added_count"] == 1
    assert deliver(client, request_id, original).json() == first.json()
    if corrected:
        # Without its notice, the live card alone still recognises the original result.
        client.post(f"/api/coach/requests/{request_id}/dismiss").raise_for_status()
        assert deliver(client, request_id, original).json() == first.json()
    changed = deliver(client, request_id, VARIANTS[variant](request_id, corrected))
    assert changed.status_code == 409
    assert len(client.get("/api/phrases?language=en").json()["items"]) == 1


@pytest.mark.parametrize("variant", VARIANTS)
def test_only_the_same_result_is_acknowledged_from_an_exact_match_notice(
    client: TestClient, variant: str
) -> None:
    first_id = sent(client)
    deliver(client, first_id, result(first_id)).raise_for_status()
    request_id = sent(client)
    original = result(request_id)
    first = deliver(client, request_id, original)
    assert first.json()["added_count"] == 0
    assert deliver(client, request_id, original).json() == first.json()
    assert deliver(client, request_id, VARIANTS[variant](request_id, False)).status_code == 409
    client.post(f"/api/coach/requests/{request_id}/dismiss").raise_for_status()
    # With the notice dismissed and no card of its own, the request is no longer known.
    assert deliver(client, request_id, original).status_code == 404
    assert len(client.get("/api/phrases?language=en").json()["items"]) == 1


def test_a_card_published_before_the_upgrade_recognises_its_original_result(
    client: TestClient,
) -> None:
    request_id = sent(client)
    original = result(request_id, corrected=True)
    deliver(client, request_id, original).raise_for_status()
    database = client.app.state.database
    with database.write() as connection:
        receipt = connection.execute("SELECT coach_receipt FROM phrases").fetchone()[0]
        result_id, digest = json.loads(receipt)["result"].split(":")
        connection.execute("DROP TABLE coach_notices")
        connection.execute("ALTER TABLE phrases DROP COLUMN coach_receipt")
        connection.execute("ALTER TABLE imports ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0")
        connection.execute("ALTER TABLE imports ADD COLUMN correction_json TEXT")
        connection.execute(
            "INSERT INTO imports (package_id, content_hash, payload, status, created_at, kind, "
            "result_id, result_hash, correction_json, added_count) "
            "VALUES (?, 'h', '{\"text\": \"definately\"}', 'added', "
            "'2026-11-01T10:00:00+00:00', 'coach', ?, ?, ?, 1)",
            (request_id, result_id, digest, '{"original":"definately","corrected":"definitely"}'),
        )
        connection.execute("UPDATE meta SET value='14' WHERE key='schema_version'")
    with TestClient(create_app()) as upgraded:
        [notice] = upgraded.get("/api/coach/inbox").json()["items"]
        assert (notice["outcome"], notice["correction"]) == ("corrected", CORRECTION)
        assert deliver(upgraded, request_id, original).json()["added_count"] == 1
        changed = deliver(upgraded, request_id, result(request_id, reference=other_reference()))
        assert changed.status_code == 409


class LostResultResponse(ClientCoachApi):
    """Publishes the result but loses the answer, as a dropped connection would."""

    def post(self, path: str, payload: dict[str, object] | None = None) -> Any:
        answer = super().post(path, payload)
        if path.endswith("/result"):
            raise TimeoutError("timed out")
        return answer


def test_coach_reports_a_declined_failure_without_losing_its_connection(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    request_id = submit_coach(client, "strongly believe").json()["request_id"]
    calls: list[tuple[str, str]] = []
    speech = SpeechRouter(PiperSpeech(None, fake=True))
    assert process_once(LostResultResponse(client), FakePreparer(calls), speech)
    assert "Phrase Gym kept “strongly believe” as it was" in capsys.readouterr().out
    assert calls == [("prepare", request_id)]
    assert len(client.get("/api/phrases?language=en").json()["items"]) == 1
    assert client.get("/api/coach/inbox").json() == {"items": [], "pending": 0}
