"""Checks that the publish workflow runs before it uploads a package."""

import argparse
import subprocess
import time
from pathlib import Path

from phrase_gym.deploy.checkout_package import checks_state
from phrase_gym.deploy.service import ServiceError
from scripts.release import SEMVER

ROOT = Path(__file__).resolve().parent.parent
POLL_SECONDS = 30
# A tag pushed right after its commit can arrive before GitHub lists the test run.
MISSING_SECONDS = 300
# Hosted jobs end after six hours; stop earlier to report the reason.
WAIT_SECONDS = 5 * 3600
FINISHED = {
    "action_required",
    "cancelled",
    "failure",
    "neutral",
    "skipped",
    "stale",
    "startup_failure",
    "timed_out",
}


def wait_for_checks(commit: str) -> None:
    started = time.monotonic()
    while True:
        try:
            state = checks_state(ROOT, commit)
        except ServiceError as error:
            state = f"unknown, {error}"
        print(f"Tests of {commit}: {state}", flush=True)
        if state == "success":
            return
        waited = time.monotonic() - started
        limit = MISSING_SECONDS if state == "missing" else WAIT_SECONDS
        if state in FINISHED or waited >= limit:
            raise RuntimeError(
                f"Not published: the tests of {commit} on main did not pass ({state}). "
                "Rerun them, then rerun this job.",
            )
        time.sleep(POLL_SECONDS)


def require_version(tag: str, folder: Path) -> None:
    if not SEMVER.fullmatch(tag):
        raise RuntimeError("Package releases require vMAJOR.MINOR.PATCH tags")
    version = tag.removeprefix("v")
    expected = {f"phrase_gym-{version}.tar.gz", f"phrase_gym-{version}-py3-none-any.whl"}
    built = {path.name for path in folder.glob("phrase_gym-*")}
    if built != expected:
        raise RuntimeError(f"Tag {tag} does not match the built files: {sorted(built)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("wait-for-checks").add_argument("commit")
    commands.add_parser("require-version").add_argument("tag")
    args = parser.parse_args()
    try:
        if args.command == "wait-for-checks":
            wait_for_checks(args.commit)
        else:
            require_version(args.tag, ROOT / "dist")
    except (RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
