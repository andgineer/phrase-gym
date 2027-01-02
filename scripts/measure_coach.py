"""Prepare real cards from a fixed input set on one route and keep every answer for review."""

import argparse
import asyncio
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import phrase_gym
from phrase_gym.coach.claude_cli import ClaudeCli
from phrase_gym.coach.cli_steps import AnswerError, CliError
from phrase_gym.coach.codex_cli import CodexCli
from phrase_gym.coach.gemini_cli import GeminiCli
from phrase_gym.coach.preparation import CardPreparer, PreparedPhrase
from phrase_gym.coach.preparation_cli import Cli, PreparationError
from phrase_gym.coach.prompt_text import language_values
from phrase_gym.coach.recognition import Recognizer
from phrase_gym.contracts.coach_contracts import CoachWork

INPUT_SETS = Path(__file__).with_name("coach_inputs.json")
SERVICE_FAILURE = "service failure"
READER_CONTEXT = ("learning_language", "meaning_language", "native_language", "level")


class CodexWithUsage(CodexCli):
    """Codex reports its token counts only in its JSON transcript."""

    @property
    def command_template(self) -> str:
        return super().command_template.replace("--color never ", "--color never --json ", 1)


class KeptCli:
    """Runs every step in a folder Coach does not delete, and times it."""

    def __init__(self, inner: Cli, folder: Path):
        self.inner = inner
        self.folder = folder
        self.steps: list[dict[str, Any]] = []

    async def ask(
        self,
        attempt: Path,  # noqa: ARG002
        step: str,
        prompt: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        started = time.monotonic()
        try:
            return await self.inner.ask(self.folder, step, prompt, schema)
        finally:
            self.steps.append({"step": step, "seconds": round(time.monotonic() - started, 1)})


def route_cli(route: str) -> Cli:
    return {"claude": ClaudeCli, "codex": CodexWithUsage, "gemini-free": GeminiCli}[route]()


def outcome_of(error: PreparationError) -> str:
    if not error.retry_helps:
        return "refused"
    cause = error.__cause__
    if isinstance(cause, (CliError, OSError)) and not isinstance(cause, AnswerError):
        return SERVICE_FAILURE
    return "invalid answer"


async def measure(work: CoachWork, route: str, cli: Cli, folder: Path) -> dict[str, Any]:
    kept = KeptCli(cli, folder)
    preparer = (Recognizer if route == "gemini-free" else CardPreparer)(kept, folder / "unused")
    values = language_values(work)
    result: dict[str, Any] = {
        "input": work.text,
        "reader": {name: values[name] for name in READER_CONTEXT},
    }
    started = time.monotonic()
    try:
        card = await preparer.prepare(work)
    except PreparationError as error:
        result |= {"outcome": outcome_of(error), "error": str(error)}
    else:
        phrase = card.phrase if isinstance(card, PreparedPhrase) else card
        result |= {
            "outcome": "card" if isinstance(card, PreparedPhrase) else "basic card",
            "card": phrase.model_dump(mode="json", exclude_none=True),
            "correction": card.correction.model_dump(mode="json") if card.correction else None,
        }
    return result | {"seconds": round(time.monotonic() - started, 1), "steps": kept.steps}


async def run(folder: Path, set_name: str, route: str, cli: Cli) -> bool:
    """Measure the inputs that have no result yet; False when the service stopped answering."""
    chosen = json.loads(INPUT_SETS.read_text(encoding="utf-8"))[set_name]
    arm = folder / f"{set_name}-{route}"
    for number, text in enumerate(chosen["inputs"], 1):
        tries = sorted(arm.glob(f"{number:02d}-try*/result.json"))
        if any(json.loads(p.read_text("utf-8"))["outcome"] != SERVICE_FAILURE for p in tries):
            continue
        attempt = arm / f"{number:02d}-try{len(tries) + 1}"
        attempt.mkdir(parents=True, exist_ok=True)
        work = CoachWork(
            package_id=f"{set_name}-{number:02d}",
            text=text,
            learning_language=chosen["language"],
            native_language="ru",
            translation=chosen["translation"],
        )
        result = await measure(work, route, cli, attempt)
        shown = json.dumps(result, ensure_ascii=False, indent=2)
        (attempt / "result.json").write_text(shown, encoding="utf-8")
        reason = f": {result['error']}" if "error" in result else ""
        print(f"{arm.name} #{number} {text!r}: {result['outcome']}{reason}", flush=True)
        if result["outcome"] == SERVICE_FAILURE:
            return False
    return True


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="A dated folder under .phrase-gym-coach/")
    parser.add_argument("set", choices=json.loads(INPUT_SETS.read_text(encoding="utf-8")))
    parser.add_argument("route", choices=("claude", "codex", "gemini-free"))
    options = parser.parse_args(arguments)
    print(f"Code under test: {Path(phrase_gym.__file__).parent}", flush=True)
    folder = options.folder.resolve()
    if not asyncio.run(run(folder, options.set, options.route, route_cli(options.route))):
        raise SystemExit("The service stopped answering. Run the same command again to continue.")


if __name__ == "__main__":
    main()
