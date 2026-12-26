import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from phrase_gym.coach.access import SubscriptionAccess
from phrase_gym.coach.agents.antigravity import agy_model_in_use
from phrase_gym.coach.agents.config import GEMINI_MODEL, ROUTE_MODELS
from phrase_gym.coach.cli_steps import AnswerError, CliError
from phrase_gym.coach.preparation import PreparedPhrase
from phrase_gym.coach.preparation_cli import PreparationError
from phrase_gym.contracts.coach_contracts import BasicCard, CoachClaim, CoachProvider

Route = Literal["codex", "claude", "gemini-free"]
ROUTE_ORDER: dict[CoachProvider, tuple[Route, ...]] = {
    "autodetect": ("codex", "claude", "gemini-free"),
    "codex": ("codex", "gemini-free"),
    "claude": ("claude", "gemini-free"),
    "gemini-free": ("gemini-free",),
}
CLI_PINS: dict[str, CoachProvider] = {"codex": "codex", "claude": "claude", "gemini": "gemini-free"}
ROUTE_LABELS: dict[str, str] = {
    "codex": "Codex subscription",
    "claude": "Claude subscription",
    "gemini-free": "Gemini free",
}


class Preparer(Protocol):
    async def prepare(self, work: CoachClaim) -> PreparedPhrase | BasicCard: ...


def model_in_use(route: Route) -> tuple[str, str]:
    model, effort = ROUTE_MODELS[route]
    if route == "gemini-free":
        # Antigravity may have replaced a rejected model for the rest of this Coach process.
        model = agy_model_in_use(GEMINI_MODEL).removeprefix("--model ")
    return model, effort


def stored_routes(path: Path) -> list[dict[str, str]]:
    try:
        routes = json.loads(path.read_text(encoding="utf-8")).get("routes")
    except (OSError, ValueError, AttributeError):
        return []
    if not isinstance(routes, list):
        return []
    return [item for item in routes if isinstance(item, dict) and "route" in item]


class RouteTrail:
    """Routes tried for one request, kept on disk so a reclaimed request skips failed routes."""

    def __init__(self, root: Path, claim: CoachClaim, requested: CoachProvider):
        self.root = root
        self.path = root / "active" / f"{claim.package_id}.json"
        self.request = claim.package_id
        self.routes: list[dict[str, str]] = stored_routes(self.path)
        self.requested = requested

    def failed(self, route: Route) -> bool:
        return any(
            item["route"] == route and item.get("outcome") == "failed" for item in self.routes
        )

    def record(self, route: Route, outcome: str, reason: str = "", attempt: Path | None = None):
        model, effort = model_in_use(route)
        entry = {"route": route, "model": model, "effort": effort, "outcome": outcome}
        if reason:
            entry["reason"] = reason
        if attempt:
            entry["attempt"] = str(attempt)
        self.routes.append(entry)
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        document = {"request": self.request, "requested": self.requested, "routes": self.routes}
        # Coach can stop mid-write; a reclaimed request must never read half a trail.
        partial = self.path.with_suffix(".tmp")
        partial.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
        partial.replace(self.path)

    def close(self, *, keep: bool) -> Path | None:
        """Ends the pass: a published card needs no trail; a failure keeps it for diagnosis."""
        if not keep:
            self.path.unlink(missing_ok=True)
            return None
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
        kept = self.root / f"{stamp}-{self.request}-routes.json"
        if self.path.is_file():
            self.path.replace(kept)
        return kept

    def summary(self) -> str:
        reasons = []
        for item in self.routes:
            label = ROUTE_LABELS.get(item["route"], item["route"])
            if item.get("outcome") == "unavailable":
                reasons.append(f"{label} unavailable: {item.get('reason', '')}")
            elif item.get("outcome") == "failed":
                reasons.append(item.get("reason", label))
        return "; ".join(reasons) or "No Coach provider could prepare this text"


def service_failure(error: PreparationError) -> bool:
    """The CLI or its service failed, as opposed to an unusable answer or failed card checks."""
    cause = error.__cause__
    return isinstance(cause, CliError) and not isinstance(cause, AnswerError)


class RoutedPreparer:
    """Tries the permitted routes in order under one request until one completes the card."""

    def __init__(
        self,
        preparers: Mapping[Route, Preparer],
        access: SubscriptionAccess,
        trails: Path,
        override: CoachProvider | None = None,
    ):
        self.preparers = preparers
        self.access = access
        self.trails = trails
        self.override = override

    async def prepare(self, work: CoachClaim) -> PreparedPhrase | BasicCard:
        requested = self.override or work.provider
        trail = RouteTrail(self.trails, work, requested)
        for route in ROUTE_ORDER[requested]:
            if trail.failed(route):
                continue
            if route in self.access.checks:
                access = await self.access.check(route)
                if not access.available:
                    trail.record(route, "unavailable", access.reason)
                    continue
            try:
                card = await self.preparers[route].prepare(work)
            except PreparationError as error:
                if not error.retry_helps:
                    trail.record(route, "rejected", str(error), error.attempt)
                    raise PreparationError(
                        str(error),
                        trail.close(keep=True),
                        retry_helps=False,
                    ) from error
                if route in self.access.checks and service_failure(error):
                    self.access.unavailable(route, str(error))
                trail.record(route, "failed", str(error), error.attempt)
                continue
            switched = bool(trail.routes)
            trail.record(route, "card")
            kept = trail.close(keep=switched)
            if switched:
                model, effort = model_in_use(route)
                print(
                    f"Coach prepared “{work.text}” with {ROUTE_LABELS[route]} ({model}, {effort}) "
                    f"after: {trail.summary()} (details: {kept})",
                    flush=True,
                )
            return card
        raise PreparationError(trail.summary(), trail.close(keep=True))
