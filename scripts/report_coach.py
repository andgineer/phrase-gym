"""Total the calls, tokens and time of measured cards and write them out for blind review."""

import argparse
import json
import random
import secrets
from collections import Counter
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from phrase_gym.coach.card_fronts import card_fronts
from phrase_gym.contracts.import_contracts import ImportPhrase

CLAUDE_TOKENS = {
    "input_tokens": "uncached input",
    "cache_read_input_tokens": "cache read",
    "cache_creation_input_tokens": "cache write",
    "output_tokens": "output",
}
TOKEN_KINDS = tuple(CLAUDE_TOKENS.values())


def records(transcript: str) -> Iterator[dict[str, Any]]:
    for line in transcript.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            yield record


def tokens(transcript: Path) -> Counter[str]:
    """Token counts of one call; empty when the route reports none, as Gemini free does."""
    used: Counter[str] = Counter()
    for record in records(transcript.read_text(encoding="utf-8", errors="replace")):
        usage = record.get("usage")
        if not isinstance(usage, dict):
            continue
        if record.get("type") == "turn.completed":
            cached = usage.get("cached_input_tokens", 0)
            used["uncached input"] += usage["input_tokens"] - cached
            used["cache read"] += cached
            used["output"] += usage["output_tokens"]
        else:
            used.update({kind: usage.get(name, 0) for name, kind in CLAUDE_TOKENS.items()})
    return used


def summary(arm: Path) -> str:
    """Every try counts towards the cost; the last try of an input is its outcome."""
    used: Counter[str] = Counter()
    last: dict[str, str] = {}
    calls = unreported = 0
    seconds = 0.0
    for path in sorted(arm.glob("*/result.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        last[path.parent.name.partition("-")[0]] = result["outcome"]
        seconds += result["seconds"]
        for transcript in path.parent.glob("*-stdout.log"):
            counted = tokens(transcript)
            calls += 1
            unreported += not counted
            used += counted
    total = used.total()
    outcomes = ", ".join(f"{count} {name}" for name, count in Counter(last.values()).items())
    lines = [
        f"## {arm.parent.name}/{arm.name}",
        "",
        f"- Inputs: {len(last)} ({outcomes})",
        f"- Calls: {calls}, {calls / len(last):.1f} per input",
        f"- Tokens: {total:,}, {total / max(1, calls - unreported):,.0f} per reported call ("
        + ", ".join(f"{kind} {used[kind]:,}" for kind in TOKEN_KINDS)
        + ")",
        f"- Time: {seconds:.0f} s, {seconds / len(last):.0f} s per input",
    ]
    if unreported:
        lines.append(f"- Calls without token counts: {unreported}")
    return "\n".join(lines) + "\n"


def blind_card(result: dict[str, Any]) -> str:
    """One card as a reviewer reads it: the fronts first, without naming version or route."""
    context = "\n".join(f"- {name}: {value}" for name, value in result["reader"].items())
    parts = [context, f"Typed: {result['input']}"]
    if result["outcome"] == "card":
        phrase = ImportPhrase.model_validate(result["card"])
        fronts = card_fronts(dict(enumerate(phrase.sentences)))
        numbered = list(enumerate(fronts, 1))
        parts += ["## Fronts", *(f"### {number}\n{front.shown}" for number, front in numbered)]
        parts += ["## Answers", "\n".join(f"{number}. {f.answer}" for number, f in numbered)]
    parts.append("## Complete result")
    complete = {name: result.get(name) for name in ("card", "correction", "error")}
    parts.append(json.dumps(complete, ensure_ascii=False, indent=2))
    return "\n\n".join(parts) + "\n"


def write_blind(arms: Sequence[Path], folder: Path) -> None:
    """Mix the last try of every input; the key stays beside the folder the reviewer gets."""
    cards = folder / "blind"
    # A second key would no longer match cards that a reviewer has already judged.
    cards.mkdir(parents=True)
    latest = {
        (arm, path.parent.name.partition("-")[0]): path
        for arm in arms
        for path in sorted(arm.glob("*/result.json"))
    }
    paths = list(latest.values())
    random.shuffle(paths)
    key = {}
    for path in paths:
        name = secrets.token_hex(4)
        result = json.loads(path.read_text(encoding="utf-8"))
        (cards / f"{name}.md").write_text(blind_card(result), encoding="utf-8")
        key[name] = "/".join(path.parts[-4:-1])
    (folder / "blind-key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="Folders measure_coach.py wrote")
    parser.add_argument("--blind", type=Path, help="New folder for the mixed cards and their key")
    options = parser.parse_args(arguments)
    found = {path.parent.parent for run in options.runs for path in run.glob("*/*/result.json")}
    arms = sorted(arm.resolve() for arm in found)
    print("\n".join(summary(arm) for arm in arms))
    if options.blind:
        write_blind(arms, options.blind)


if __name__ == "__main__":
    main()
