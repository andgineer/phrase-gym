import asyncio
import base64
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from phrase_gym.coach.piper_speech import PiperSpeech
from phrase_gym.contracts.reference_wav import pcm_wav

Package = dict[str, Any]


def sentence(text: str, *hidden: str, **changes: object) -> dict[str, object]:
    return {
        "sentence_id": "s1",
        "text": text,
        "hidden": [{"text": part} for part in hidden],
        "meaning": "What the hidden words mean.",
        "hints": ["first hint", "second clue"],
        **changes,
    }


def numbered_sentence(index: int, **changes: object) -> dict[str, object]:
    return sentence(
        f"Complete phrase number {index}.",
        f"phrase number {index}",
        meaning=f"Meeting situation number {index}.",
        hints=[f"hint {index}", f"clue {index}"],
        **changes,
    )


def phrase(index: int, **changes: object) -> dict[str, object]:
    return {
        "item_id": f"meeting-{index}",
        "target": f"phrase number {index}",
        "explanation": "Use it to communicate naturally in a meeting.",
        "sentences": [numbered_sentence(index)],
        "usage_contexts": ["meetings"],
        **changes,
    }


def deadline_phrase(**changes: object) -> dict[str, object]:
    """One item with two sentence cards."""
    return {
        "item_id": "at-the-latest",
        "target": "at the latest",
        "explanation": "**At the latest** names the last acceptable time.",
        "sentences": [
            sentence(
                "Please have the parcel ready by five at the latest.",
                "at the latest",
                meaning="not after that time",
                hints=["at / la..."],
            ),
            sentence(
                "You'll need to be out by noon at the latest.",
                "at the latest",
                sentence_id="s2",
                meaning="no later than that",
                partner_line="When do we have to leave the flat?",
                hints=["the la... / deadline"],
            ),
        ],
        "usage_contexts": ["deadlines"],
        **changes,
    }


def lesson(lesson_id: str, title: str, phrases: list[dict[str, object]]) -> dict[str, object]:
    return {"lesson_id": lesson_id, "title": title, "phrases": phrases}


def make_package(
    package_id: str = "course-meetings-v1",
    lessons: list[dict[str, object]] | None = None,
    source_id: str = "course-meetings",
    language: str = "en",
) -> Package:
    return {
        "format": "phrase-gym.package",
        "version": 4,
        "package_id": package_id,
        "source_id": source_id,
        "source_label": "Course · Meetings",
        "source_link": "https://example.test/meetings",
        "learning_language": language,
        "meaning_language": "ru" if language == "de" else language,
        "lessons": lessons
        or [lesson("unit-1", "Meetings", [phrase(index) for index in range(1, 6)])],
    }


def phrases_of(package: Package) -> list[dict[str, Any]]:
    return [item for unit in package["lessons"] for item in unit["phrases"]]


def longer_reference(extra_ms: int) -> str:
    """Silent audio whose length tells it apart from the usual fake speech."""
    return base64.b64encode(pcm_wav(b"\x00\x00" * (22 * (100 + extra_ms)), 22_050)).decode()


def references(package: Package) -> dict[str, dict[str, str]]:
    speech = PiperSpeech(None, fake=True)
    language = package["learning_language"]
    return {
        item["item_id"]: {
            entry["sentence_id"]: base64.b64encode(
                asyncio.run(speech.synthesize(entry["text"], language)),
            ).decode()
            for entry in item["sentences"]
        }
        for item in phrases_of(package)
    }


def publish(
    client: TestClient,
    package: Package,
    audio: dict[str, dict[str, str]] | None = None,
    *,
    unmet: bool = False,
) -> dict[str, Any]:
    """Most tests are about recall, so phrases arrive past their learning steps unless unmet."""
    response = client.post(
        "/api/imports",
        json={"package": package, "references": audio or references(package)},
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "added"
    if not unmet:
        with client.app.state.database.write() as connection:
            connection.execute("UPDATE phrases SET next_stage='recall' WHERE studied_at IS NULL")
    return response.json()


def coach_references(*keys: str) -> dict[str, str]:
    return {key: silent_reference() for key in keys or ("s1", "s2")}


def silent_reference() -> str:
    return base64.b64encode(
        asyncio.run(PiperSpeech(None, fake=True).synthesize("x", "en"))
    ).decode()


def coach_card(item_id: str, **changes: object) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "target": "strongly believe",
        "explanation": "Target chunk: strongly believe. Say you are sure about an opinion.",
        "sentences": [
            sentence(
                "We strongly believe this will help.",
                "strongly believe",
                meaning="truly think",
                hints=["strong / bel...", "strongly / be..."],
            ),
            sentence(
                "I strongly believe she is right about this.",
                "strongly believe",
                sentence_id="s2",
                meaning="am sure",
                hints=["stro... / that"],
            ),
        ],
        "usage_contexts": ["opinions"],
        **changes,
    }


def spoken_reference(client: TestClient, phrase_id: str, position: int = 0) -> bytes:
    sentences = client.get(f"/api/phrases/{phrase_id}").json()["sentences"]
    response = client.get(sentences[position]["reference_url"])
    assert response.status_code == 200, response.text
    return response.content


COACH_TEST_LESSON = "Coach practice"


def fresh_request_id() -> str:
    return f"coach-{uuid4()}"


def coach_payload(text: str, language: str = "en") -> dict[str, object]:
    return {
        "request_id": fresh_request_id(),
        "text": text,
        "learning_language": language,
        "destination": {"kind": "new", "name": COACH_TEST_LESSON},
    }


def submit_coach(client: TestClient, text: str, language: str = "en"):
    payload = coach_payload(text, language)
    choices = client.get("/api/lessons/destinations", params={"language": language})
    for lesson_choice in choices.json():
        if lesson_choice["title"] == COACH_TEST_LESSON:
            payload["destination"] = {"kind": "existing", "lesson_id": lesson_choice["id"]}
            break
    return client.post("/api/coach/requests", json=payload)


def prepare_typed(client: TestClient, typed: str, **changes: object) -> dict[str, Any]:
    submitted = submit_coach(client, typed).json()
    work = client.post("/api/imports/coach/next").json()
    assert work == {
        "package_id": submitted["request_id"],
        "text": typed.strip(),
        "learning_language": "en",
        "native_language": "ru",
        "translation": False,
        "provider": "autodetect",
        "speech_backend": "auto",
    }
    card = coach_card(work["package_id"], **changes)
    response = client.post(
        f"/api/imports/{work['package_id']}/result",
        json={
            "result_id": work["package_id"],
            "phrase": card,
            "references": coach_references(*(entry["sentence_id"] for entry in card["sentences"])),
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def upload_take(
    client: TestClient,
    card: dict[str, Any],
    take_id: str,
    audio: bytes = b"complete saved take",
    captured_at: str = "2026-10-28T10:00:00+00:00",
    **snapshot: object,
) -> Any:
    return client.post(
        "/api/recordings",
        json={
            "id": take_id,
            "phrase_id": card["phrase_id"],
            "sentence_id": card["sentence_id"],
            "view_token": card["view_token"],
            "mode": card["mode"],
            "kind": card["kind"],
            "stage": card["stage"],
            "prompt": card["prompt"],
            "hint": card["hint"],
            "captured_at": captured_at,
            "mime_type": "audio/webm",
            "duration_ms": 700,
            "complete": True,
            "audio_base64": base64.b64encode(audio).decode(),
            **snapshot,
        },
    )


def request_status(client: TestClient, request_id: str) -> dict[str, Any]:
    """A Coach request's import status; a finished request reads from its notice or card."""
    response = client.get(f"/api/imports/{request_id}")
    if response.status_code != 404:  # noqa: PLR2004
        return response.json()
    finished = {"package_id": request_id, "status": "added", "error": None, "added_count": 1}
    for item in client.get("/api/coach/inbox").json()["items"]:
        if item["request_id"] == request_id and item["outcome"] == "rejected":
            return finished | {"status": "error", "error": item["reason"], "added_count": None}
        if item["request_id"] == request_id and item["outcome"] == "in_library":
            return finished | {"added_count": 0}
    with client.app.state.database.read() as connection:
        published = connection.execute(
            "SELECT COUNT(*) FROM phrases WHERE source_id='phrase-gym-coach' AND item_id=?",
            (request_id,),
        ).fetchone()[0]
    assert published, f"{request_id} is neither waiting nor finished"
    return finished
