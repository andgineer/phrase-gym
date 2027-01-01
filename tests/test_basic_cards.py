import base64
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server import publication
from tests.phrase_packages import (
    coach_card,
    coach_references,
    request_status,
    sentence,
    silent_reference,
    submit_coach,
)
from tests.practice_client import Practice

SENTENCE = "We strongly believe this will work"
GAPPED = "We __________ this will work"
INSTRUCTION = "Say the whole word or phrase."


def parts(*texts: str) -> list[dict[str, str]]:
    return [{"text": text} for text in texts]


def basic(**changes: object) -> dict[str, object]:
    return {
        "target": "strongly believe",
        "text": SENTENCE,
        "hidden": parts("strongly believe"),
        **changes,
    }


def claimed(client: TestClient, text: str = SENTENCE) -> str:
    request_id = submit_coach(client, text).json()["request_id"]
    assert client.post("/api/imports/coach/next").json()["package_id"] == request_id
    return request_id


def post_result(
    client: TestClient, request_id: str, card: dict[str, object], reference: str | None = None
):
    return client.post(
        f"/api/imports/{request_id}/result",
        json={
            "result_id": request_id,
            "basic": card,
            "references": {"s1": reference or silent_reference()},
        },
    )


def coach_phrases(client: TestClient) -> list[dict[str, object]]:
    lessons = client.get("/api/lessons?language=en").json()["items"]
    return [
        phrase
        for lesson in lessons
        if lesson["title"] == "Coach practice"
        for phrase in client.get(
            "/api/phrases", params={"language": "en", "lesson_id": lesson["id"]}
        ).json()["items"]
    ]


def reference_files(data_dir: Path) -> list[Path]:
    folder = data_dir / "references"
    return sorted(folder.iterdir()) if folder.exists() else []


def test_a_basic_card_practises_the_source_gap_and_reveals_the_sentence_with_its_audio(
    client: TestClient,
) -> None:
    request_id = claimed(client)
    reference = silent_reference()
    response = post_result(client, request_id, basic(), reference)
    assert response.json() == {
        "package_id": request_id,
        "status": "added",
        "error": None,
        "added_count": 1,
    }
    assert [(phrase["target"], phrase["text"]) for phrase in coach_phrases(client)] == [
        ("strongly believe", SENTENCE)
    ]

    practice = Practice(client)
    card = practice.reach_recall()
    prompt = {"text": GAPPED, "meaning": None, "situation": None, "partner_line": None}
    assert (card["instruction"], card["prompt"]) == (None, prompt)
    assert (card["hint"], card["answer"]) == (None, None)
    answer = practice.reveal(card)["answer"]
    assert answer["text"] == SENTENCE
    assert (answer["explanation"], answer["usage_contexts"]) == ("", [])
    audio = client.get(answer["reference_url"])
    assert audio.content == base64.b64decode(reference)

    details = client.get(f"/api/phrases/{card['phrase_id']}").json()
    assert [entry["text"] for entry in details["sentences"]] == [SENTENCE]
    assert (details["target"], details["explanation"]) == ("strongly believe", "")


def test_replaying_a_completed_result_creates_no_duplicate(client: TestClient) -> None:
    request_id = claimed(client)
    reference = silent_reference()
    first = post_result(client, request_id, basic(), reference)
    again = post_result(client, request_id, basic(), reference)
    assert again.json() == first.json()
    other = post_result(client, request_id, basic(hidden=parts("rong", "lie")), reference)
    assert other.status_code == 409
    assert len(coach_phrases(client)) == 1
    # Sending the same sentence again prepares it; the identical card is not added twice.
    resubmitted = submit_coach(client, SENTENCE).json()["request_id"]
    assert resubmitted != request_id
    assert post_result(client, resubmitted, basic(), reference).json()["added_count"] == 0
    assert len(coach_phrases(client)) == 1


def test_failed_audio_publishes_no_card(client: TestClient, tmp_path: Path) -> None:
    request_id = claimed(client)
    bad = base64.b64encode(b"not a wave file").decode()
    response = post_result(client, request_id, basic(), bad)
    assert response.status_code == 409
    assert "invalid reference audio" in response.text
    assert coach_phrases(client) == []
    assert reference_files(tmp_path) == []
    assert request_status(client, request_id)["status"] == "preparing"


def test_a_failed_publication_leaves_no_partial_card(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request_id = claimed(client)

    def broken_insert(*_: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(publication, "_insert_sentences", broken_insert)
    with pytest.raises(sqlite3.OperationalError):
        post_result(client, request_id, basic())
    monkeypatch.undo()
    assert reference_files(tmp_path) == []
    assert client.get("/api/lessons?language=en").json()["all_lessons"]["phrase_count"] == 0
    assert request_status(client, request_id)["status"] == "preparing"
    assert post_result(client, request_id, basic()).json()["status"] == "added"


@pytest.mark.parametrize(
    "changes",
    [
        {"hidden": parts("this")},
        {"hidden": []},
        {"hidden": parts("firmly believe")},
        {"instruction": "Say strongly believe."},
        {"easier": parts("strongly believe")},
        {"easier": parts("this")},
        {"text": "We think this will work"},
        {"text": "We totally doubt this will work"},
        {"hidden": parts("believe this")},
        {"hidden": parts("this wi")},
        {"correction": {"original": "strongly belive", "corrected": "strongly believed"}},
    ],
)
def test_a_basic_result_must_conceal_the_target_and_reveal_it(
    client: TestClient, changes: dict[str, object]
) -> None:
    request_id = claimed(client)
    assert post_result(client, request_id, basic(**changes)).status_code == 422
    assert coach_phrases(client) == []


@pytest.mark.parametrize(
    ("target", "text", "hidden", "shown"),
    [
        (
            "misunderstanding",
            "misunderstanding",
            "understandi",
            "mis___________ng",
        ),
        (
            "come up with",
            "She came up with a brilliant plan overnight.",
            "came up with",
            "She __________ a brilliant plan overnight.",
        ),
    ],
)
def test_a_long_partial_form_or_an_inflected_gap_publishes(
    client: TestClient, target: str, text: str, hidden: str, shown: str
) -> None:
    request_id = claimed(client)
    card = basic(target=target, text=text, hidden=parts(hidden))
    assert post_result(client, request_id, card).json()["status"] == "added"
    assert Practice(client).reach_recall()["prompt"]["text"] == shown


@pytest.mark.parametrize(
    ("text", "hidden"),
    [
        ("She came up with a brilliant plan overnight.", "up with a"),
        ("She came up with a brilliant plan overnight.", "a brilliant plan"),
        ("She came up with a plan, and he comes up with another.", "came up with"),
    ],
)
def test_a_gap_that_is_not_a_hidden_form_of_the_target_is_refused(
    client: TestClient, text: str, hidden: str
) -> None:
    request_id = claimed(client)
    card = basic(target="come up with", text=text, hidden=parts(hidden))
    assert post_result(client, request_id, card).status_code == 422
    assert coach_phrases(client) == []


@pytest.mark.parametrize("keys", [(), ("s2",), ("s1", "s2")])
def test_a_basic_result_needs_the_reference_of_its_own_sentence(
    client: TestClient, keys: tuple[str, ...]
) -> None:
    request_id = claimed(client)
    audio = {key: silent_reference() for key in keys}
    body = {"result_id": request_id, "basic": basic(), "references": audio}
    response = client.post(f"/api/imports/{request_id}/result", json=body)
    assert response.status_code == 409
    assert "References do not match the sentences" in response.text
    assert coach_phrases(client) == []


def test_a_result_carries_exactly_one_card(client: TestClient) -> None:
    request_id = claimed(client)
    url = f"/api/imports/{request_id}/result"
    both = {
        "result_id": request_id,
        "basic": basic(),
        "phrase": coach_card(request_id),
        "references": coach_references(),
    }
    assert client.post(url, json=both).status_code == 422
    neither = {"result_id": request_id, "references": coach_references()}
    assert client.post(url, json=neither).status_code == 422
    assert coach_phrases(client) == []


@pytest.mark.parametrize("native_language", ["ru", "en"])
def test_a_corrected_wording_is_shown_in_the_coach_inbox_and_never_on_the_card(
    client: TestClient, native_language: str
) -> None:
    settings = client.get("/api/settings").json()
    changed = settings | {"native_language": native_language}
    assert client.patch("/api/settings", json=changed).status_code == 200
    request_id = claimed(client, "definately")
    correction = {"original": "definately", "corrected": "definitely"}
    card = basic(
        target="definitely",
        text="definitely",
        hidden=parts("inite"),
        instruction=INSTRUCTION,
        correction=correction,
    )
    assert post_result(client, request_id, card).json()["status"] == "added"
    practice = Practice(client)
    shown = practice.reach_recall()
    assert (shown["prompt"]["text"], shown["instruction"]) == ("def_____ly", INSTRUCTION)
    answer = practice.reveal(shown)["answer"]
    assert (answer["text"], answer["explanation"]) == ("definitely", "")
    assert "definately" not in str(shown) + str(answer)
    [item] = client.get("/api/coach/inbox").json()["items"]
    assert item == {
        "request_id": request_id,
        "text": "definately",
        "learning_language": "en",
        "outcome": "corrected",
        "reason": None,
        "correction": correction,
        "needs_lesson": False,
    }
    assert client.post(f"/api/coach/requests/{request_id}/dismiss").status_code == 200
    assert client.get("/api/coach/inbox").json()["items"] == []


def phrase_result(
    request_id: str, correction: dict[str, str] | None, *spoken: str, **card: object
) -> dict[str, object]:
    result: dict[str, object] = {
        "result_id": request_id,
        "phrase": coach_card(request_id, **card),
        "references": coach_references(*spoken),
    }
    return result | ({"correction": correction} if correction else {})


@pytest.mark.parametrize(
    "correction",
    [
        {"original": "stongly believe", "corrected": "strongly doubt"},
        {"original": "strongly believe", "corrected": "strongly believe"},
        {"original": "stongly", "corrected": "strong"},
    ],
)
def test_a_phrase_correction_must_change_the_input_into_whole_words_of_the_target(
    client: TestClient, correction: dict[str, str]
) -> None:
    request_id = claimed(client, "stongly believe")
    url = f"/api/imports/{request_id}/result"
    assert client.post(url, json=phrase_result(request_id, correction)).status_code == 422
    basic_with_both = {
        "result_id": request_id,
        "basic": basic(),
        "references": coach_references("s1"),
    }
    basic_with_both["correction"] = {"original": "stongly", "corrected": "strongly"}
    assert client.post(url, json=basic_with_both).status_code == 422


def test_a_correction_whose_original_was_not_typed_is_refused(client: TestClient) -> None:
    request_id = claimed(client, "stongly believe")
    correction = {"original": "s", "corrected": "strongly believe"}
    response = client.post(
        f"/api/imports/{request_id}/result", json=phrase_result(request_id, correction)
    )
    assert response.status_code == 409
    assert coach_phrases(client) == []


@pytest.mark.parametrize(
    ("language", "typed", "target", "text", "hidden"),
    [
        ("de", "das auto", "das Auto", "Wir fahren mit dem Auto.", "dem Auto"),
        ("en", "comming", "come", "She is coming home.", "coming"),
    ],
)
def test_a_correction_describes_the_target_even_when_the_example_inflects_it(
    client: TestClient, language: str, typed: str, target: str, text: str, hidden: str
) -> None:
    sent = submit_coach(client, typed, language)
    request_id = sent.json()["request_id"]
    client.post("/api/imports/coach/next")
    correction = {"original": typed, "corrected": target}
    lines = [sentence(text, hidden)]
    result = phrase_result(request_id, correction, "s1", target=target, sentences=lines)
    response = client.post(f"/api/imports/{request_id}/result", json=result)
    assert response.status_code == 200, response.text
    [item] = client.get("/api/coach/inbox").json()["items"]
    assert (item["outcome"], item["correction"]) == ("corrected", correction)


def test_a_phrase_correction_stays_off_the_card_and_is_kept_for_the_coach_inbox(
    client: TestClient,
) -> None:
    request_id = claimed(client, "stongly believe")
    correction = {"original": "stongly believe", "corrected": "strongly believe"}
    result = phrase_result(request_id, correction)
    response = client.post(f"/api/imports/{request_id}/result", json=result)
    assert response.status_code == 200, response.text
    again = client.post(f"/api/imports/{request_id}/result", json=result)
    assert again.status_code == 200, again.text
    shown = Practice(client).reach_recall()
    answer = Practice(client).reveal(shown)["answer"]
    assert answer["explanation"] == result["phrase"]["explanation"]
    assert "stongly" not in str(shown) + str(answer)
    [item] = client.get("/api/coach/inbox").json()["items"]
    assert (item["outcome"], item["correction"]) == ("corrected", correction)
