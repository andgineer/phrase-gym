import shutil
import subprocess
from pathlib import Path

from phrase_gym.deploy.service import ServiceError


def _run(folder: Path, *command: str) -> None:
    # Windows starts npm only through its resolved npm.cmd path.
    program = shutil.which(command[0])
    if not program:
        raise ServiceError(f"Building a version from source needs {command[0]}.")
    result = subprocess.run([program, *command[1:]], cwd=folder, check=False)  # noqa: S603
    if result.returncode:
        raise ServiceError(f"{' '.join(command)} failed; see above.")


def _commit(checkout: Path, ref: str) -> str:
    command = ["git", "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}"]
    try:
        result = subprocess.run(  # noqa: S603
            command,
            cwd=checkout,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise ServiceError(f"git is not available: {error}") from error
    if result.returncode:
        raise ServiceError(
            f"{checkout} has no tag or commit {ref}. If it is on GitHub, run git fetch --tags.",
        )
    return result.stdout.strip()


def build_ref(checkout: Path, ref: str, folder: Path) -> Path:
    """Builds the package of a tag or commit in a copy, so unfinished edits stay out of it."""
    commit = _commit(checkout, ref)
    source, output = folder / "source", folder / "package"
    print(f"Building {ref} (commit {commit[:7]})", flush=True)
    # Sharing objects also reaches a commit that no branch holds any more.
    _run(folder, "git", "clone", "--quiet", "--shared", "--no-checkout", str(checkout), str(source))
    _run(source, "git", "checkout", "--quiet", "--detach", commit)
    _run(source, "npm", "--prefix", "frontend", "ci")
    _run(source, "npm", "--prefix", "frontend", "run", "build")
    _run(source, "uv", "build", "--wheel", "--out-dir", str(output))
    (wheel,) = output.glob("*.whl")
    return wheel
