import asyncio
import base64
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from phrase_gym.coach.access import AccessCheck, SubscriptionAccess
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.messages import message
from phrase_gym.coach.preparation import CardPreparer, PreparationError, PreparedPhrase
from phrase_gym.coach.recognition import Recognizer
from phrase_gym.coach.routing import CLI_PINS, Preparer, Route, RoutedPreparer
from phrase_gym.coach.speech_backend import MissingVoiceError
from phrase_gym.coach.speech_routing import SpeechRouter, configured_speech
from phrase_gym.contracts.coach_contracts import BasicCard, CoachClaim

MAX_TCP_PORT = 65_535
# The server holds an idle claim open this long, so new work starts at once without polling.
WAIT_SECONDS = 24 * 60 * 60
REQUEST_SECONDS = 90
RETRY_SECONDS = 2


class CoachApi:
    def __init__(self, base_url: str):
        parsed = urlsplit(base_url)
        try:
            port = parsed.port
        except ValueError:
            port = None
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.username is not None
            or parsed.password is not None
            or port is None
            or not 1 <= port <= MAX_TCP_PORT
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Coach requires a loopback Phrase Gym URL")
        self.base_url = f"http://{parsed.hostname}:{port}"

    def post(
        self,
        path: str,
        payload: dict[str, object] | None = None,
        wait: int = 0,
    ) -> Any:
        body = json.dumps(payload or {}).encode()
        request = urllib.request.Request(  # noqa: S310
            f"{self.base_url}/api/imports/{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        timeout = wait + REQUEST_SECONDS
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.load(response)


def routed_preparer(
    codex: CodexCli,
    claude: ClaudeCli,
    gemini: GeminiCli,
    cli: str | None = None,
) -> RoutedPreparer:
    """Every route Coach may use; an explicit --cli pins one for this process over Settings."""
    preparers: dict[Route, Preparer] = {
        "codex": CardPreparer(codex, codex.attempts),
        "claude": CardPreparer(claude, claude.attempts),
        "gemini-free": Recognizer(gemini, gemini.attempts),
    }
    access = SubscriptionAccess(
        {"codex": AccessCheck.codex(codex), "claude": AccessCheck.claude(claude)},
    )
    return RoutedPreparer(preparers, access, claude.attempts, CLI_PINS[cli] if cli else None)


def configured_preparer(cli: str | None = None) -> RoutedPreparer:
    return routed_preparer(
        CodexCli(os.environ.get("PHRASE_GYM_CODEX", "codex")),
        ClaudeCli(os.environ.get("PHRASE_GYM_CLAUDE", "claude")),
        GeminiCli(os.environ.get("PHRASE_GYM_AGY", "agy")),
        cli,
    )


async def prepare(work: dict[str, object], preparer: Preparer, speech: SpeechRouter) -> dict:
    claimed = CoachClaim.model_validate(work)
    package_id = claimed.package_id
    try:
        speak = await speech.provide_voice(claimed.learning_language, claimed.speech_backend)
    except MissingVoiceError as error:
        # A setup gap, not a language decision: the same text is prepared once a voice exists.
        raise PreparationError(message("no_voice", claimed.native_language)) from error
    card = await preparer.prepare(claimed)
    audio = await speak(card.phrase.text if isinstance(card, PreparedPhrase) else card.text)
    result: dict[str, object] = {
        "result_id": package_id,
        "reference": base64.b64encode(audio).decode(),
    }
    if isinstance(card, BasicCard):
        result["basic"] = card.model_dump(mode="json", exclude_none=True)
        return result
    result["phrase"] = card.phrase.model_dump(mode="json", exclude_none=True)
    if card.correction:
        result["correction"] = card.correction.model_dump(mode="json")
        result["target"] = card.target
    return result


def refusal(error: urllib.error.HTTPError) -> str:
    try:
        detail = json.loads(error.read() or b"{}").get("detail")
    except (OSError, ValueError, AttributeError):
        detail = None
    if isinstance(detail, list):
        detail = "; ".join(
            f"{'.'.join(str(part) for part in item.get('loc', []))}: {item.get('msg')}"
            for item in detail
            if isinstance(item, dict)
        )
    return detail if isinstance(detail, str) and detail else str(error)


def claim(api: CoachApi, wait: int) -> dict[str, Any] | None:
    if not wait:
        return api.post("coach/next")
    return api.post(f"coach/next?wait={wait}", wait=wait)


def process_once(api: CoachApi, preparer: Preparer, speech: SpeechRouter, wait: int = 0) -> bool:
    work = claim(api, wait)
    if work is None:
        return False
    package_id = work["package_id"]
    print(f"Coach is preparing “{work['text']}” ({work['learning_language']}).", flush=True)
    started = time.monotonic()
    details = ""
    retry_helps = True
    try:
        api.post(f"{package_id}/result", asyncio.run(prepare(work, preparer, speech)))
        seconds = time.monotonic() - started
        print(f"Coach published “{work['text']}” after {seconds:.0f} s.", flush=True)
        return True
    except urllib.error.HTTPError as error:
        reason = refusal(error)[:1000]
    except (OSError, ValueError, RuntimeError) as error:
        reason = str(error)[:1000]
        if isinstance(error, PreparationError):
            retry_helps = error.retry_helps
            details = f" (details: {error.attempt})" if error.attempt else ""
    print(f"Coach could not prepare “{work['text']}”: {reason}{details}", flush=True)
    try:
        api.post(f"{package_id}/failure", {"error": reason, "retry_helps": retry_helps})
    except urllib.error.HTTPError as error:
        # The request finished or was dismissed meanwhile; the server keeps what it has.
        print(f"Phrase Gym kept “{work['text']}” as it was: {refusal(error)}", flush=True)
    return True


def run_coach(url: str, *, once: bool = False, cli: str | None = None) -> None:
    api = CoachApi(url)
    preparer = configured_preparer(cli)
    speech = configured_speech()
    print(f"Coach is waiting for work from Phrase Gym at {api.base_url}.", flush=True)
    unreachable = False
    while True:
        try:
            # A quick claim while reconnecting reports the restored connection at once.
            process_once(api, preparer, speech, 0 if once or unreachable else WAIT_SECONDS)
            if unreachable:
                print("Coach reconnected to Phrase Gym.", flush=True)
            unreachable = False
        except (OSError, urllib.error.HTTPError) as error:
            if not unreachable:
                print(
                    f"Coach cannot reach Phrase Gym: {error}; retrying every {RETRY_SECONDS} s.",
                    flush=True,
                )
            unreachable = True
        if once:
            return
        if unreachable:
            time.sleep(RETRY_SECONDS)
