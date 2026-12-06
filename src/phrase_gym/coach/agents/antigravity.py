"""Antigravity (agy) launch and retired-model fallback copied from news-recap's runner."""

import json
import logging
import shlex
import threading
import time
from collections.abc import Callable
from pathlib import Path

from phrase_gym.coach.agents.antigravity_discovery import discover_models
from phrase_gym.coach.agents.antigravity_errors import AGY_MODEL_REJECTED, read_stderr_safe
from phrase_gym.coach.agents.subprocess import SubprocessResult

logger = logging.getLogger(__name__)


_USAGE_BREAKDOWN_KEYS = (
    "input_tokens",
    "output_tokens",
    "thinking_tokens",
    "cache_read_tokens",
    "total_tokens",
)


def _unwrap_agy_envelope(result: SubprocessResult) -> dict[str, int] | None:
    """Replace agy's ``--output-format json`` envelope in stdout with its response text.

    The envelope's error goes to stderr, where quota/auth detection looks.
    """
    try:
        envelope = json.loads(result.stdout_path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(envelope, dict) or "response" not in envelope:
        return None
    result.stdout_path.write_text(envelope.get("response") or "", "utf-8")
    if error := envelope.get("error"):
        with result.stderr_path.open("a", encoding="utf-8") as f:
            f.write(f"\n{error}\n")
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return None
    return {k: v for k, v in usage.items() if k in _USAGE_BREAKDOWN_KEYS and isinstance(v, int)}


_EFFORT_LEVELS = ("minimal", "low", "medium", "high", "xhigh", "max")
_MAX_AGY_FALLBACKS = 3

# Configured model flags → replacement that completed a launch, kept for this Coach process.
_agy_model_switches: dict[str, str] = {}
_agy_switch_lock = threading.Lock()


def agy_model_in_use(model: str) -> str:
    return _agy_model_switches.get(model, model)


def launch_agy(
    launch: Callable[[str], SubprocessResult],
    model: str,
    command_template: str,
    step_name: str,
    saved: Path | None = None,
) -> tuple[SubprocessResult, dict[str, int] | None]:
    """Run agy, then each live free-tier replacement at most once, only on model rejection."""
    with _agy_switch_lock:
        if model not in _agy_model_switches and saved and (choice := saved_choice(saved, model)):
            _agy_model_switches[model] = choice
        selected = _agy_model_switches.get(model, model)
    result = launch(selected)
    usage = _unwrap_agy_envelope(result)
    if not _agy_rejected_model(result):
        return result, usage

    with _agy_switch_lock:
        _agy_model_switches.pop(model, None)
    attempted = {_normalized(selected), _normalized(model)}
    replacements = [m for m in _agy_fallback_models(model, command_template) if m not in attempted]
    for replacement in replacements[:_MAX_AGY_FALLBACKS]:
        logger.warning(
            "%s: antigravity rejected %r — trying available model %r",
            step_name,
            selected,
            replacement,
        )
        selected = replacement
        result = launch(replacement)
        usage = _unwrap_agy_envelope(result)
        if _agy_rejected_model(result):
            continue
        if result.exit_code == 0 and read_stderr_safe(result.stdout_path):
            with _agy_switch_lock:
                _agy_model_switches[model] = replacement
            if saved:
                _save_choice(saved, model, replacement)
            logger.warning("%s: using %r instead of %r from now on", step_name, replacement, model)
        return result, usage
    logger.error("%s: no free-tier Antigravity model replaced %r", step_name, model)
    return result, usage


def _agy_rejected_model(result: SubprocessResult) -> bool:
    return result.exit_code != 0 and bool(
        AGY_MODEL_REJECTED.search(read_stderr_safe(result.stderr_path)),
    )


def _normalized(flags: str) -> str:
    return shlex.join(shlex.split(flags))


def _agy_model_request(flags: str) -> tuple[str, str, list[str]]:
    """Separate the model family and effort from other flags; Low when no effort is given."""
    args = iter(shlex.split(flags))
    options: dict[str, str] = {}
    other: list[str] = []
    for arg in args:
        key, sep, value = arg.partition("=")
        if key in ("--model", "--effort"):
            options[key] = value if sep else next(args, "")
        else:
            other.append(arg)
    model = options.get("--model", "")
    base, _, suffix = model.rpartition("-")
    if suffix not in _EFFORT_LEVELS:
        base, suffix = model, "low"
    return base, options.get("--effort", suffix), other


def _agy_fallback_models(flags: str, command_template: str) -> list[str]:
    """Models the live free account offers at the same effort, the CLI's own family first."""
    catalog = discover_models(shlex.split(command_template)[0])
    if catalog is None:
        return []
    if catalog.tier_id != "free-tier":
        logger.error(
            "Automatic Antigravity fallback requires verified free-tier access; got tier %r",
            catalog.tier_id,
        )
        return []
    base, effort, other = _agy_model_request(flags)
    current_base, _, _ = _agy_model_request(f"--model {catalog.current_model_id}")
    # Entitlements establish eligibility, not family names, version numbers or API prices.
    ordered = dict.fromkeys((f"{base}-{effort}", f"{current_base}-{effort}", *catalog.model_ids))
    candidates = [
        shlex.join(["--model", model_id, *other])
        for model_id in ordered
        if model_id in catalog.model_ids
        and model_id.startswith("gemini-")
        and model_id.endswith(f"-{effort}")
    ]
    if not candidates:
        logger.error(
            "No free-tier Gemini with effort %r is available. agy lists: %s",
            effort,
            ", ".join(catalog.model_ids) or "(no models)",
        )
    return candidates


def saved_choice(path: Path, model: str) -> str | None:
    """The replacement saved by an earlier Coach run, while the package still configures *model*."""
    try:
        saved = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict) or saved.get("rejected") != model:
        return None
    replacement = saved.get("replacement")
    return replacement if isinstance(replacement, str) and replacement else None


def _save_choice(path: Path, rejected: str, replacement: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps({"rejected": rejected, "replacement": replacement}), "utf-8")
        partial.replace(path)
    except OSError as error:
        logger.warning("Antigravity model %r worked but could not be saved: %s", replacement, error)


def inject_agy_log_file(run_args: str | list[str], log_path: Path) -> str | list[str]:
    """Redirect agy's internal log to our stderr file so quota/auth errors are captured."""
    flag = "--log-file"
    if isinstance(run_args, list):
        if flag not in run_args:
            run_args = [run_args[0], flag, log_path.as_posix(), *run_args[1:]]
        return run_args
    if flag not in run_args:
        head, _, tail = run_args.partition(" ")
        run_args = f"{head} {flag} {shlex.quote(log_path.as_posix())} {tail}"
    return run_args


# Coach's own pacing from the routing decision: one launch at a time, starts spaced apart.
_launch_lock = threading.Lock()
_last_launch = [float("-inf")]


def paced[T](launch: Callable[[], T], delay: float, stop_event: threading.Event) -> T:
    with _launch_lock:
        wait = _last_launch[0] + delay - time.monotonic()
        if wait > 0:
            stop_event.wait(wait)
        _last_launch[0] = time.monotonic()
        return launch()
