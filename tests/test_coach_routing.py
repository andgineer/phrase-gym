import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.coach.agents import antigravity
from phrase_gym.coach.agents.config import GEMINI_MODEL
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.piper_speech import PiperSpeech
from phrase_gym.coach.preparation import PreparedPhrase
from phrase_gym.coach.routing import Preparer, Route, RoutedPreparer
from phrase_gym.coach.speech_routing import SpeechRouter
from phrase_gym.coach.worker import process_once, routed_preparer
from phrase_gym.contracts.coach_contracts import BasicCard, CoachClaim
from tests import fake_cli
from tests.coach_client import ClientCoachApi
from tests.phrase_packages import submit_coach

VENDORS = ("codex", "claude", "gemini")


@pytest.fixture(autouse=True)
def fresh_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-home"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex-home"))
    monkeypatch.setattr(antigravity, "_agy_model_switches", {})
    monkeypatch.setattr(antigravity, "_last_launch", [float("-inf")])


class Coach:
    """Coach over fake Codex, Claude and Antigravity executables configured per test."""

    def __init__(self, tmp_path: Path, cli: str | None = None, **options: dict[str, str]):
        self.attempts = tmp_path / "attempts"
        self.bins = {}
        for vendor in VENDORS:
            (tmp_path / vendor).mkdir()
            self.bins[vendor] = fake_cli.executable(
                tmp_path / vendor, vendor, attempts_under=tmp_path, **options.get(vendor, {})
            )
        self.preparer = routed_preparer(
            CodexCli(str(self.bins["codex"]), timeout=10, attempts=self.attempts),
            ClaudeCli(str(self.bins["claude"]), timeout=10, attempts=self.attempts),
            GeminiCli(str(self.bins["gemini"]), timeout=10, attempts=self.attempts, launch_delay=0),
            cli,
        )

    def launches(self) -> dict[str, list[str]]:
        return {vendor: fake_cli.launches(self.bins[vendor]) for vendor in VENDORS}

    def trails(self) -> list[dict[str, object]]:
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(self.attempts.glob("*-routes.json"))
        ]


def send(client: TestClient, text: str) -> str:
    response = submit_coach(client, text)
    return response.json()["request_id"]


def choose(client: TestClient, provider: str) -> None:
    settings = client.get("/api/settings").json()
    assert client.put("/api/settings", json=settings | {"coach_provider": provider}).is_success


def run(client: TestClient, preparer: object, text: str) -> dict[str, object]:
    request_id = send(client, text)
    assert process_once(
        ClientCoachApi(client), preparer, SpeechRouter(PiperSpeech(None, fake=True))
    )
    return client.get(f"/api/imports/{request_id}").json()


def card_kind(client: TestClient) -> list[str]:
    with client.app.state.database.read() as connection:
        rows = connection.execute("SELECT instruction FROM phrases").fetchall()
    return sorted("basic" if row["instruction"] else "enriched" for row in rows)


PREPARED = ["prepare", "review"]


def test_autodetect_prepares_with_codex_when_its_subscription_is_available(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path)
    assert run(client, coach.preparer, "reluctant")["status"] == "added"
    assert coach.launches() == {"codex": ["status", *PREPARED], "claude": [], "gemini": []}
    assert coach.trails() == []
    assert list(coach.attempts.glob("active/*")) == []


def test_autodetect_moves_on_in_order_and_records_each_switch_without_account_details(
    client: TestClient, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    coach = Coach(tmp_path, codex={"status": "logged-out"}, claude={"failure": "usage-limit"})
    # Antigravity has already replaced the configured model earlier in this Coach run.
    antigravity._agy_model_switches[GEMINI_MODEL] = "--model gemini-9-new-family-low"
    status = run(client, coach.preparer, "reluctant")
    assert status["status"] == "added"
    assert card_kind(client) == ["basic"]
    assert coach.launches() == {
        "codex": ["status"],
        "claude": ["status", "prepare"],
        "gemini": ["recognize"],
    }
    [trail] = coach.trails()
    assert trail["requested"] == "autodetect"
    assert [
        (item["route"], item["model"], item["effort"], item["outcome"]) for item in trail["routes"]
    ] == [
        ("codex", "gpt-6.1-sol", "medium", "unavailable"),
        ("claude", "claude-opus-5-5", "medium", "failed"),
        ("gemini-free", "gemini-9-new-family-low", "low", "card"),
    ]
    assert trail["routes"][0]["reason"] == "not logged in"
    assert trail["routes"][1]["reason"].startswith("Claude: rate limit hit")
    assert "learner@example.com" not in json.dumps(trail)
    claimed, printed = capsys.readouterr().out.split("\n", 1)
    assert claimed == "Coach is preparing “reluctant” (en)."
    assert printed.startswith(
        "Coach prepared “reluctant” with Gemini free (gemini-9-new-family-low"
    )


def test_a_pinned_subscription_falls_back_to_gemini_free_and_stays_pinned(
    client: TestClient, tmp_path: Path
) -> None:
    choose(client, "claude")
    coach = Coach(tmp_path, claude={"failure": "subscription-limit"})
    assert run(client, coach.preparer, "reluctant")["status"] == "added"
    assert run(client, coach.preparer, "by and large")["status"] == "added"
    assert client.get("/api/settings").json()["coach_provider"] == "claude"
    launches = coach.launches()
    # The pin stays, but the failed subscription is remembered as unavailable for a while.
    assert launches["codex"] == []
    assert launches["claude"] == ["status", "prepare"]
    assert launches["gemini"] == ["recognize", "recognize"]
    assert card_kind(client) == ["basic", "basic"]


def test_an_explicit_cli_overrides_the_provider_chosen_in_settings(
    client: TestClient, tmp_path: Path
) -> None:
    choose(client, "claude")
    coach = Coach(tmp_path, cli="codex")
    assert run(client, coach.preparer, "reluctant")["status"] == "added"
    assert coach.launches() == {"codex": ["status", *PREPARED], "claude": [], "gemini": []}


def test_gemini_free_runs_without_any_subscription_check(
    client: TestClient, tmp_path: Path
) -> None:
    choose(client, "gemini-free")
    coach = Coach(tmp_path)
    assert run(client, coach.preparer, "reluctant")["status"] == "added"
    assert coach.launches() == {"codex": [], "claude": [], "gemini": ["recognize"]}


def test_a_failed_review_discards_the_draft_and_the_next_route_prepares_afresh(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path, codex={"failure": "usage-limit@review"})
    assert run(client, coach.preparer, "reluctant")["status"] == "added"
    assert card_kind(client) == ["enriched"]
    launches = coach.launches()
    assert launches["codex"] == ["status", "prepare", "review"]
    assert launches["claude"] == ["status", *PREPARED]
    [trail] = coach.trails()
    failed = trail["routes"][0]
    assert failed["outcome"] == "failed" and failed["reason"].endswith("(during review)")
    # The discarded draft stays only in the failed attempt's private folder.
    assert (Path(failed["attempt"]) / "prepare-answer.json").exists()


def test_an_input_rejection_ends_the_request_without_trying_other_routes(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path)
    status = run(client, coach.preparer, "insufficient zzz")
    assert status["status"] == "error"
    assert coach.launches() == {"codex": ["status", "prepare"], "claude": [], "gemini": []}
    [outcome] = client.get("/api/coach/inbox").json()["items"]
    assert outcome["outcome"] == "rejected"
    assert client.get("/api/practice/facts?language=en").json()["notices"] == []


def test_exhausting_every_route_gives_one_retryable_service_failure(
    client: TestClient, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    coach = Coach(
        tmp_path,
        codex={"status": "api-key"},
        claude={"status": "logged-out"},
        gemini={"failure": "subscription-limit"},
    )
    status = run(client, coach.preparer, "reluctant")
    assert status["status"] == "error"
    reason = str(status["error"])
    assert reason.startswith(
        "Codex subscription unavailable: signed in with an API key, not a subscription; "
        "Claude subscription unavailable: not logged in; "
        "Gemini: Antigravity weekly quota exhausted"
    )
    [outcome] = client.get("/api/coach/inbox").json()["items"]
    assert outcome["outcome"] == "failed"
    [notice] = client.get("/api/practice/facts?language=en").json()["notices"]
    assert notice["label"] == "reluctant"
    [trail] = coach.trails()
    [kept] = coach.attempts.glob("*-routes.json")
    claimed, printed = capsys.readouterr().out.splitlines()
    assert claimed == "Coach is preparing “reluctant” (en)."
    assert printed.endswith(f"(details: {kept})")
    assert [item["outcome"] for item in trail["routes"]] == ["unavailable", "unavailable", "failed"]


class Interrupted:
    """Stops Coach the first time this route runs, as a closed terminal would."""

    def __init__(self, inner: Preparer):
        self.inner = inner
        self.calls = 0

    async def prepare(self, work: CoachClaim) -> PreparedPhrase | BasicCard:
        self.calls += 1
        if self.calls == 1:
            raise KeyboardInterrupt
        return await self.inner.prepare(work)


def test_a_reclaimed_request_skips_failed_routes_and_publishes_once(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path, codex={"failure": "usage-limit"})
    routed = coach.preparer
    preparers: dict[Route, Preparer] = dict(routed.preparers)
    preparers["claude"] = Interrupted(preparers["claude"])
    preparer = RoutedPreparer(preparers, routed.access, routed.trails)
    request_id = send(client, "reluctant")
    api = ClientCoachApi(client)
    with pytest.raises(KeyboardInterrupt):
        process_once(api, preparer, SpeechRouter(PiperSpeech(None, fake=True)))
    assert client.get(f"/api/imports/{request_id}").json()["status"] == "preparing"
    assert process_once(api, preparer, SpeechRouter(PiperSpeech(None, fake=True)))
    status = client.get(f"/api/imports/{request_id}").json()
    assert (status["status"], status["added_count"]) == ("added", 1)
    # The second pass skipped the route that had already failed for this request.
    assert coach.launches()["codex"] == ["status", "prepare"]
    assert not process_once(api, preparer, SpeechRouter(PiperSpeech(None, fake=True)))
    assert card_kind(client) == ["enriched"]


def test_a_claim_reaches_coach_with_the_provider_and_routes_by_it(tmp_path: Path) -> None:
    coach = Coach(tmp_path)
    claim = CoachClaim(
        package_id="coach-direct",
        text="reluctant",
        learning_language="en",
        native_language="ru",
        translation=False,
        provider="gemini-free",
    )
    card = asyncio.run(coach.preparer.prepare(claim))
    assert card.target == "reluctant"
    assert coach.launches()["gemini"] == ["recognize"]


def test_failed_card_checks_leave_the_subscription_available(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path)
    assert run(client, coach.preparer, "stubborn")["status"] == "added"
    assert run(client, coach.preparer, "stubborn again")["status"] == "added"
    codex = coach.launches()["codex"]
    assert (codex.count("status"), codex.count("prepare")) == (1, 2)


def test_an_unreadable_route_trail_reads_as_a_fresh_start(
    client: TestClient, tmp_path: Path
) -> None:
    coach = Coach(tmp_path)
    request_id = send(client, "reluctant")
    (coach.attempts / "active").mkdir(parents=True)
    (coach.attempts / "active" / f"{request_id}.json").write_text(
        '{"routes": [{"route": "co', encoding="utf-8"
    )
    assert process_once(
        ClientCoachApi(client), coach.preparer, SpeechRouter(PiperSpeech(None, fake=True))
    )
    assert client.get(f"/api/imports/{request_id}").json()["status"] == "added"
    assert coach.launches()["codex"] == ["status", *PREPARED]
    assert list(coach.attempts.glob("active/*")) == []
