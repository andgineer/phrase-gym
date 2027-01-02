import argparse
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from phrase_gym.deploy.checkout_package import build_ref
from phrase_gym.deploy.server_release import wheel_version
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import __version__, source_checkout


def add_package_options(parser: argparse.ArgumentParser) -> None:
    package = parser.add_mutually_exclusive_group()
    package.add_argument(
        "--ref",
        help="Build and deploy this version tag or commit of the source checkout; an install "
        "from source always needs it",
    )
    package.add_argument(
        "--wheel",
        type=Path,
        help="Deploy this package file instead of the published release",
    )


def require_package(args: argparse.Namespace) -> None:
    checkout = source_checkout()
    if args.wheel:
        wheel_version(args.wheel)
    elif args.ref:
        if checkout is None:
            raise ServiceError(
                "--ref builds from source, so it needs Phrase Gym installed with -e.",
            )
    elif checkout:
        raise ServiceError(
            f"Phrase Gym is installed from source in {checkout}. Name the version to deploy: "
            "--ref v1.2.3 for a release, --ref HEAD for the latest commit, or any commit hash.",
        )
    elif "+" in __version__:
        raise ServiceError(
            f"Version {__version__} was built from source and is not on PyPI. Deploy its package "
            "file with --wheel.",
        )


@contextmanager
def chosen_package(args: argparse.Namespace) -> Iterator[Path | None]:
    """The package file to deploy, or None for the published release of this version."""
    require_package(args)
    checkout = source_checkout()
    if not args.ref or checkout is None:
        yield args.wheel
        return
    with tempfile.TemporaryDirectory(prefix="phrase-gym-package-") as build:
        yield build_ref(checkout, args.ref, Path(build))


def package_version(wheel: Path | None) -> str:
    return wheel_version(wheel) if wheel else __version__
