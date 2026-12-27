"""Fake `codex exec`, `claude -p` and `agy -p`; answer Coach prompts without a model."""

import json
import os
import re
import sys
import time
from pathlib import Path

from tests.executables import python_program

SOURCE_SEPARATOR = " — "


def executable(  # noqa: PLR0913
    directory: Path,
    vendor: str = "codex",
    *,
    status: str = "subscription",
    failure: str = "",
    attempts_under: Path | None = None,
) -> Path:
    """A fake CLI; *failure* such as "usage-limit" or "usage-limit@review" fails every match.

    The fake names each step from Coach's attempt files under *attempts_under* (*directory*).
    """
    # The runner recognizes Antigravity by its command name.
    wrapper = directory / ("agy" if vendor == "gemini" else f"fake-{vendor}")
    settings = {
        "VENDOR": vendor,
        "STATUS": status,
        "FAILURE": failure,
        "LAUNCHES": f"{wrapper}-launches",
        "ATTEMPTS": str((attempts_under or directory).resolve()),
    }
    return python_program(
        wrapper,
        f"import runpy, sys\nsys.path.insert(0, {str(Path(__file__).parents[1])!r})\n"
        f"runpy.run_path({str(Path(__file__))!r}, "
        f"init_globals={settings!r}, run_name='__main__')\n",
    )


def launches(wrapper: Path) -> list[str]:
    folder = Path(f"{str(wrapper).removesuffix('.exe')}-launches")
    return [path.read_text(encoding="utf-8") for path in sorted(folder.glob("*"))]


def record_launch(step: str) -> None:
    # One file each: on Windows two processes appending to one file can overwrite each other.
    folder = Path(globals()["LAUNCHES"])
    folder.mkdir(exist_ok=True)
    (folder / f"{time.time_ns()}-{os.getpid()}").write_text(step, encoding="utf-8")


# Login reports as the CLIs print them; "unknown" stands for output Coach cannot interpret.
STATUS_OUTPUT = {
    "claude": {
        "subscription": json.dumps(
            {
                "loggedIn": True,
                "authMethod": "claude.ai",
                "apiProvider": "firstParty",
                "email": "learner@example.com",
                "subscriptionType": "pro",
            }
        ),
        "api-key": json.dumps({"loggedIn": True, "authMethod": "api_key"}),
        "logged-out": json.dumps({"loggedIn": False}),
        "unknown": "error: unknown command 'auth'",
    },
    "codex": {
        "subscription": "Logged in using ChatGPT",
        "api-key": "Logged in using an API key - sk-proj-***",
        "logged-out": "Not logged in",
        "unknown": "error: unrecognized subcommand 'login'",
    },
}


# The fake writes each layer in the language the prompt names, as a model would.
EXAMPLES = {
    "English": ["She felt {} today.", "They like {} here.", "You know {} too."],
    "German": ["Das ist {}.", "Hier steht {} heute.", "Wir sagen {} oft."],
}
MEANING_WORDS = {"Russian": ("значение", "Цель"), "German": ("Bedeutung", "Ziel")}


def card(
    typed: str, step: str, layers: tuple[str, str] = ("English", "English")
) -> dict[str, object]:
    learning, meaning = layers
    sense, label = MEANING_WORDS.get(meaning, ("sense", "Target"))
    original, _, source = typed.partition(SOURCE_SEPARATOR)
    target = original
    for typo, fixed in CORRECTIONS.items():
        target = target.replace(typo, fixed)
    correction = {"original": original, "corrected": target} if target != original else None
    word = len(target.split()) == 1
    first = target.split()[0]
    half = max(1, len(first) // 2)
    leaky = (
        "stubborn" in typed
        or ("leaky" in typed and step == "prepare")
        or ("sticky" in typed and step in ("prepare", "revise"))
        or ("brittle" in typed and step == "revise-2")
    )
    # The first draft copies a source that still holds the typo; a revision writes its own example.
    copied = bool(source) and not (correction and step.startswith("revise") and original in source)
    texts = [example.format(target) for example in EXAMPLES[learning][: 3 if word else 2]]
    if copied:
        texts[0] = source
    # Two letters fewer than the easier puzzle of a single word shows.
    few = max(1, half - 2)
    hints = [f"{first[:few]}... / one", f"{first[: max(1, few - 1)]}... / two"]
    # An easier puzzle hides the last word of an expression or the end of a single word.
    tail = first[half:] if word else target.split()[-1]
    sentences = [
        {
            "text": text,
            "hidden": [{"text": target, "occurrence": None}],
            "meaning": f"{sense} {index}",
            "situation": None,
            "partner_line": None,
            "hints": [target, hints[1]] if leaky and index == 1 else hints,
            "easier": [
                {"hidden": [{"text": tail, "occurrence": None}], "hints": [f"last {index}"]}
            ],
        }
        for index, text in enumerate(texts, 1)
    ]
    return {
        "outcome": "ready",
        "reason": "",
        "target": target,
        "correction": correction,
        "card": {
            "explanation": f"{label}: {target}.",
            "sentences": sentences,
            "usage_contexts": ["coach test"],
            "detailed_explanation": None,
        },
    }


REJECTIONS = {
    "zzqx": {
        "English": "This is not an English word or expression.",
        "Russian": "Это не английское слово и не выражение.",
    },
    "Guten Morgen": {
        "English": "This is German, not English.",
        "Russian": "Это немецкий текст, а не английский.",
    },
    "I am very tired": {
        "English": "This is English, not German.",
        "Russian": "Это английский текст, а не немецкий.",
    },
    "fom": {
        "English": "“fom” could be several English words, such as from or form.",
        "Russian": "«fom» может быть разными английскими словами, например from или form.",
    },
}
CORRECTIONS = {
    "definately": "definitely",
    "belive": "believe",
    "die tür": "die Tür",
    "Krankenhuas": "Krankenhaus",
}
INFLECTIONS = {"come up with": "came up with"}
LONGEST_SENTENCE = 200


def recognition(typed: dict[str, str]) -> dict[str, object]:
    text = typed["text"]
    # Each fake rejection judges text that is not in the requested learning language.
    foreign = {"Guten Morgen": "English", "I am very tired": "German"}
    rejected = next(
        (
            reason
            for key, reason in REJECTIONS.items()
            if key in text
            and foreign.get(key, typed["learning_language"]) == typed["learning_language"]
        ),
        None,
    )
    if rejected:
        return {
            "outcome": "reject",
            "original_span": "",
            "target": "",
            "source": "",
            "source_span": "",
            "source_usable": False,
            "reason": rejected[typed["native_language"]],
        }
    original, _, source = text.partition(SOURCE_SEPARATOR)
    # A short sentence offers a span; longer text stays one target that no card can hold.
    if not source and len(text.split()) >= 4 and len(text) <= LONGEST_SENTENCE:
        source, original = text, " ".join(text.split()[1:3])
    target = original
    for typo, fixed in CORRECTIONS.items():
        target = target.replace(typo, fixed)
    # A misspelled source sentence is faulty surroundings for the target.
    usable = bool(source) and "tomorow" not in source
    inflected = INFLECTIONS.get(target, target)
    return {
        "outcome": "accept",
        "original_span": original,
        "target": target,
        "source": source,
        "source_span": (inflected if inflected in source else target) if usable else "",
        "source_usable": usable,
        "reason": "",
    }


def answer(typed: str, step: str, layers: tuple[str, str]) -> dict[str, object]:
    if step.startswith("review"):
        findings = []
        # "leaky" is fixed by the first revision; "picky", "brittle" and "stubborn" keep drawing
        # findings, and the last revision of "brittle" breaks a rule;
        # "sticky" keeps its leak through the first revision while the second review stays silent.
        first_only = ("leaky", "sticky", "giveup")
        first = step == "review" and any(word in typed for word in first_only)
        if first or any(word in typed for word in ("stubborn", "picky", "brittle")):
            findings = [
                {
                    "field": "sentences.0.hints.0",
                    "problem": "The hint gives the whole target.",
                    "correction": "Use a partial form.",
                }
            ]
        return {"findings": findings}
    if "insufficient" in typed or ("giveup" in typed and step.startswith("revise")):
        return {
            "outcome": "insufficient",
            "reason": "No English word or expression was found in the input.",
            "target": "",
            "correction": None,
            "card": None,
        }
    return card(typed, step, layers)


CODEX_FAILURES = {
    "echo-transcript": None,
    "logged-out": "ERROR: Not logged in. Run `codex login` first.",
    "usage-limit": "ERROR: unexpected status 429 Too Many Requests",
    "subscription-limit": "ERROR: You've hit your usage limit. Visit "
    "https://chatgpt.com/settings/usage or try again at Nov 13th, 2026 4:58 PM.",
}
CLAUDE_FAILURES = {
    "echo-transcript": None,
    "logged-out": "Invalid API key · Please run /login",
    "usage-limit": "API Error: 429 Too Many Requests",
    "subscription-limit": "You've hit your 5-hour limit · resets 6pm (Europe/Belgrade)",
}
GEMINI_FAILURES = {
    "echo-transcript": None,
    "logged-out": "You are not logged into Antigravity.",
    "usage-limit": "E1115 10:00:00.000000 1 client.go:1] RetryableQuotaError: You have "
    "exhausted your capacity on this model.",
    "subscription-limit": "Individual quota reached. Resets in 103h45m22s",
}


def typed_input(prompt: str) -> str | dict[str, str]:
    return json.loads(re.search(r"<learner_input>\n(.*?)\n</learner_input>", prompt, re.S)[1])


def fail(vendor: str, typed: str, prompt: str, step: str) -> None:
    failures = {"codex": CODEX_FAILURES, "gemini": GEMINI_FAILURES}.get(vendor, CLAUDE_FAILURES)
    forced, _, only_step = globals().get("FAILURE", "").partition("@")
    if forced and step.startswith(only_step):
        typed = forced
    for key, message in failures.items():
        if key not in typed:
            continue
        if message is None:
            print(f"user\n{prompt}\nI could not finish.", file=sys.stderr)
        elif vendor == "codex" or message.startswith(("API Error", "E1115")):
            print(message, file=sys.stderr)
        elif vendor == "gemini":
            print(json.dumps({"status": "ERROR", "response": "", "error": message}))
        else:
            print(
                json.dumps(
                    {"type": "result", "subtype": "success", "is_error": True, "result": message}
                )
            )
        sys.exit(1)


def respond(vendor: str, arguments: list[str], answer_value: object | None, step: str) -> None:
    if vendor == "codex":
        output = Path(arguments[arguments.index("--output-last-message") + 1])
        output.write_text(
            "{not json" if answer_value is None else json.dumps(answer_value), encoding="utf-8"
        )
        print(output.read_text(encoding="utf-8"))
        return
    if vendor == "gemini":
        # news-recap's Antigravity command with the runner's log file.
        assert arguments[-2] == "-p", arguments
        assert {"--dangerously-skip-permissions", "--log-file"} <= set(arguments), arguments
        response = "I could not decide." if answer_value is None else json.dumps(answer_value)
        print(json.dumps({"status": "SUCCESS", "response": f"```json\n{response}\n```"}))
        return
    envelope = {"type": "result", "subtype": "success", "is_error": False, "result": "done"}
    if answer_value is not None:
        envelope["structured_output"] = answer_value
    print(json.dumps(envelope))


def task(vendor: str, arguments: list[str]) -> tuple[str, str]:
    bootstrap = re.fullmatch(r"Read your task from (.+) and execute it\.", arguments[-1])
    if bootstrap:
        # The runner writes the file-delivered task into the empty folder the CLI runs in.
        prompt_path = Path(bootstrap[1])
        assert prompt_path.parent.parent == Path.cwd(), (prompt_path, Path.cwd())
        prompt = prompt_path.read_text(encoding="utf-8")
    else:
        assert vendor != "gemini", "Gemini free keeps the prompt file"
        prompt = arguments[-1]
    if vendor == "codex":
        answer_path = Path(arguments[arguments.index("--output-last-message") + 1])
        step_prompt = answer_path.with_name(answer_path.name.replace("-answer.json", "-prompt.md"))
    else:
        # Coach keeps each step's prompt in its attempt folder, written just before launch.
        written = Path(globals()["ATTEMPTS"]).glob("**/*-prompt.md")
        step_prompt = max(
            (path for path in written if path.read_text(encoding="utf-8") == prompt),
            key=lambda path: path.stat().st_mtime_ns,
        )
    assert step_prompt.read_text(encoding="utf-8") == prompt
    return prompt, step_prompt.name.removesuffix("-prompt.md")


def main() -> None:
    # runpy replaces argv[0], so the wrapper passes the vendor it imitates as a global.
    vendor = globals().get("VENDOR", "codex")
    arguments = sys.argv[1:]
    if arguments[:2] in (["auth", "status"], ["login", "status"]):
        record_launch("status")
        print(STATUS_OUTPUT[vendor][globals().get("STATUS", "subscription")])
        return
    prompt, step = task(vendor, arguments)
    # Both reading sessions run at once, so only their number is certain, not their order.
    record_launch(step.replace("-easier", ""))
    if prompt == "ECHO-ENVIRONMENT":
        respond(vendor, arguments, {"environment": sorted(os.environ)}, step)
        return
    if prompt == "ECHO-CWD":
        respond(vendor, arguments, {"cwd": os.getcwd()}, step)
        return
    if prompt == "Reply OK":
        fail(vendor, "", prompt, step)
        respond(vendor, arguments, {"reply": "OK"}, step)
        return
    if step.startswith("attempt"):
        # The reader gets fronts only, so nothing the learner typed can steer this answer.
        fail(vendor, "", prompt, step)
        puzzles = re.findall(r"^Puzzle (\d+)$", prompt, re.M)
        attempts = [{"puzzle": int(at), "answer": "a guess", "others": []} for at in puzzles]
        respond(vendor, arguments, {"attempts": attempts}, step)
        return
    typed = typed_input(prompt)
    text = typed["text"] if isinstance(typed, dict) else typed
    fail(vendor, text, prompt, step)
    if "slow" in text:
        print(os.getpid(), file=sys.stderr, flush=True)
        time.sleep(30)
    if "malformed" in text:
        value = None
    elif isinstance(typed, dict):
        value = recognition(typed)
    else:
        learning = re.search(r"Learning language: (\w+),", prompt)
        meaning = re.search(r"Meaning-layer language: (\w+)\.", prompt)
        layers = (learning[1] if learning else "English", meaning[1] if meaning else "English")
        value = answer(typed, step, layers)
    respond(vendor, arguments, value, step)


if __name__ == "__main__":
    main()
