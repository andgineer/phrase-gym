"""A fake `agy` that answers prompts for accepted models and reports a catalog over `agy acp`."""

import json
from pathlib import Path

from tests.executables import python_program

REJECTION = (
    'invalid model selection (--model "{model}" --effort ""): model {model} is not '
    "recognized as a known model or custom model in settings\nAvailable models:\n  Gemini"
)
HYDROGEN = (
    "gemini-4-hydrogen-high",
    "gemini-4-hydrogen-xhigh",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-low",
)

_SCRIPT = """\
import json, os, sys, time
from pathlib import Path

here = Path(sys.argv[0]).parent
config = json.loads((here / "agy.json").read_text(encoding="utf-8"))
if sys.argv[1:2] == ["acp"]:
    with (here / "acp.txt").open("a") as log:
        log.write(json.dumps({"keys": sorted(k for k in os.environ if k.endswith("_API_KEY"))}))
        log.write("\\n")
        for line in sys.stdin:
            request = json.loads(line)
            log.write(json.dumps(request) + "\\n")
            log.flush()
            if "method" not in request:
                continue
            if request["method"] == "initialize":
                # A server-initiated request must be refused before the answer arrives.
                print(json.dumps({"jsonrpc": "2.0", "id": 99, "method": "fs/read", "params": {}}))
                result = {"protocolVersion": 1}
            else:
                result = config["session"]
                if result is None:
                    sys.exit(0)
            print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}))
            sys.stdout.flush()
    sys.exit(0)
model = sys.argv[sys.argv.index("--model") + 1]
with (here / "asked.txt").open("a") as asked:
    asked.write(f"{model} {time.monotonic()} {' '.join(sys.argv[1:-1])}\\n")
if model in config["quota"]:
    print(json.dumps({"status": "ERROR", "response": "", "error": "Individual quota reached."}))
    sys.exit(1)
if model not in config["accepted"]:
    error = config["rejection"].format(model=model)
    print(json.dumps({"status": "ERROR", "response": "", "error": error}))
    sys.exit(1)
answer = json.dumps({"model": model})
print(json.dumps({"status": "SUCCESS", "response": f"Here it is: {answer}",
                  "usage": {"total_tokens": 42}}))
"""


def session(
    models: tuple[str, ...] = HYDROGEN,
    current: str | None = None,
    tier: str = "free-tier",
) -> dict:
    return {
        "_meta": {"antigravity": {"tier": {"id": tier, "name": "Antigravity Starter Quota"}}},
        "models": {
            "currentModelId": current or models[0],
            "availableModels": [{"modelId": model, "name": model} for model in models],
        },
    }


def fake_agy(
    directory: Path,
    accepted: tuple[str, ...] = ("gemini-4-hydrogen-low",),
    catalog: dict | None = None,
    quota: tuple[str, ...] = (),
    *,
    closes_discovery: bool = False,
) -> str:
    """Answers only models in *accepted*, refuses *quota* models, lists *catalog* over ACP."""
    directory.mkdir(parents=True, exist_ok=True)
    config = {
        "accepted": list(accepted),
        "quota": list(quota),
        "session": None if closes_discovery else catalog or session(),
        "rejection": REJECTION,
    }
    (directory / "agy.json").write_text(json.dumps(config), encoding="utf-8")
    return str(python_program(directory / "agy", _SCRIPT))


def asked(directory: Path) -> list[str]:
    path = directory / "asked.txt"
    return (
        [line.split()[0] for line in path.read_text(encoding="utf-8").splitlines()]
        if path.exists()
        else []
    )


def acp_log(directory: Path) -> list[dict]:
    path = directory / "acp.txt"
    return (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if path.exists()
        else []
    )
