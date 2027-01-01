import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from phrase_gym.deploy import checkout_package
from phrase_gym.deploy.checkout_package import build_ref
from phrase_gym.deploy.service import ServiceError

WHEEL = "phrase_gym-1.0.1+gabc1234-py3-none-any.whl"


def git(folder, *args):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    signing = ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
    result = subprocess.run(
        ["git", *identity, *signing, *args], cwd=folder, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


@pytest.fixture
def checkout(monkeypatch, tmp_path):
    """A real repository with a release and a later local commit; only the builders are fakes."""
    folder, build = tmp_path / "checkout", tmp_path / "build"
    folder.mkdir()
    build.mkdir()
    git(folder, "init", "-q")
    for content in ("released", "later"):
        (folder / "app.py").write_text(content, encoding="utf-8")
        git(folder, "add", ".")
        git(folder, "commit", "-qm", content)
        if content == "released":
            git(folder, "tag", "v1.0.1")
    found = SimpleNamespace(folder=folder, build=build, built=[], fail_on=None)
    real = subprocess.run

    def run(command, **options):
        name = Path(command[0]).name
        if name not in {"npm", "uv"}:
            return real(command, **options)
        found.built.append((name, (Path(options["cwd"]) / "app.py").read_text(encoding="utf-8")))
        if name == "uv":
            output = Path(command[-1])
            output.mkdir()
            (output / WHEEL).write_bytes(b"package")
        return subprocess.CompletedProcess(command, int(name == found.fail_on))

    programs = {"git": shutil.which("git")}
    monkeypatch.setattr(checkout_package.subprocess, "run", run)
    monkeypatch.setattr(checkout_package.shutil, "which", lambda name: programs.get(name, name))
    return found


def test_a_release_tag_is_built_from_its_own_files(checkout):
    assert build_ref(checkout.folder, "v1.0.1", checkout.build).name == WHEEL
    assert checkout.built == [("npm", "released"), ("npm", "released"), ("uv", "released")]


def test_a_local_commit_is_built_without_the_unfinished_edits(checkout):
    (checkout.folder / "app.py").write_text("unfinished", encoding="utf-8")
    short = git(checkout.folder, "rev-parse", "--short", "HEAD")
    for ref, folder in ((short, "short"), ("HEAD", "head")):
        (checkout.build / folder).mkdir()
        build_ref(checkout.folder, ref, checkout.build / folder)
    assert {content for _, content in checkout.built} == {"later"}
    assert (checkout.folder / "app.py").read_text(encoding="utf-8") == "unfinished"


def test_a_commit_that_no_branch_holds_is_still_built(checkout):
    commit = git(checkout.folder, "rev-parse", "HEAD")
    git(checkout.folder, "reset", "-q", "--hard", "v1.0.1")
    build_ref(checkout.folder, commit, checkout.build)
    assert checkout.built[-1] == ("uv", "later")


@pytest.mark.parametrize("ref", ["v9.9.9", "abcdef1", "--help"])
def test_an_unknown_version_is_refused_before_building(checkout, ref):
    with pytest.raises(ServiceError, match=f"no tag or commit {ref}"):
        build_ref(checkout.folder, ref, checkout.build)
    assert checkout.built == []


def test_a_failed_build_stops_the_deployment(checkout):
    checkout.fail_on = "npm"
    with pytest.raises(ServiceError, match="npm --prefix frontend ci failed"):
        build_ref(checkout.folder, "HEAD", checkout.build)
    assert len(checkout.built) == 1
