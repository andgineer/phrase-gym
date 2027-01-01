import json
import shutil
import subprocess
from pathlib import Path

from phrase_gym.deploy.service import ServiceError

CHECKS_WORKFLOW = "ci.yml"


def _program(name: str) -> str:
    # Windows starts npm only through its resolved npm.cmd path.
    found = shutil.which(name)
    if not found:
        raise ServiceError(f"Deploying a source checkout needs {name}.")
    return found


def _git(checkout: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603
        [_program("git"), *args],
        cwd=checkout,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise ServiceError(f"git {args[0]} failed in {checkout}: {result.stderr.strip()}")
    return result.stdout.strip()


def _require_committed(checkout: Path, message: str) -> None:
    if changes := _git(checkout, "status", "--porcelain"):
        raise ServiceError(f"{message}\n{changes}")


def checks_state(checkout: Path, commit: str) -> str:
    """Returns GitHub's conclusion, the status of an unfinished run, or "missing"."""
    command = (
        f"run list --workflow {CHECKS_WORKFLOW} --commit {commit} --branch main --event push "
        "--limit 1 --json status,conclusion"
    )
    try:
        result = subprocess.run(  # noqa: S603
            [_program("gh"), *command.split()],
            cwd=checkout,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except subprocess.TimeoutExpired as error:
        raise ServiceError("GitHub did not answer in time") from error
    if result.returncode:
        raise ServiceError(result.stderr.strip())
    runs = json.loads(result.stdout)
    return (runs[0]["conclusion"] or runs[0]["status"]) if runs else "missing"


def _warn_unless_checked(checkout: Path, commit: str) -> None:
    try:
        state = checks_state(checkout, commit)
    except ServiceError as error:
        state = f"unknown, {error}"
    if state != "success":
        print(f"Warning: GitHub tests have not passed for this commit ({state}).", flush=True)


def build_checkout(checkout: Path, output: Path) -> Path:
    _require_committed(checkout, "Commit these changes first; only a commit can be deployed:")
    commit = _git(checkout, "rev-parse", "HEAD")
    print(f"Building commit {commit[:7]} from {checkout}", flush=True)
    _warn_unless_checked(checkout, commit)
    for command in (
        ("npm", "--prefix", "frontend", "ci"),
        ("npm", "--prefix", "frontend", "run", "build"),
        ("uv", "build", "--wheel", "--out-dir", str(output)),
    ):
        result = subprocess.run(  # noqa: S603
            [_program(command[0]), *command[1:]],
            cwd=checkout,
            check=False,
        )
        if result.returncode:
            raise ServiceError(f"{' '.join(command)} failed; see above.")
    _require_committed(checkout, "The build changed committed files; commit them first:")
    (wheel,) = output.glob("*.whl")
    return wheel
