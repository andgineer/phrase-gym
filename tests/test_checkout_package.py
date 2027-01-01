import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from phrase_gym.deploy import checkout_package
from phrase_gym.deploy.checkout_package import build_checkout, checks_state
from phrase_gym.deploy.service import ServiceError

WHEEL = "phrase_gym-1.0.1+gabc1234-py3-none-any.whl"


@pytest.fixture
def checkout(monkeypatch, tmp_path):
    """A real repository, with GitHub and the build tools replaced."""
    folder = tmp_path / "checkout"
    folder.mkdir()
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
    (folder / "client.js").write_text("built", encoding="utf-8")
    for command in (["init", "-q"], ["add", "."], [*identity, "commit", "-qm", "first"]):
        subprocess.run(["git", *command], cwd=folder, check=True)
    found = SimpleNamespace(
        folder=folder,
        output=tmp_path / "output",
        built=[],
        runs=[{"status": "completed", "conclusion": "success"}],
        github_error="",
        rebuilt_client="built",
        fail_on=None,
    )
    found.output.mkdir()
    real = subprocess.run

    def run(command, **options):
        if command[0] == "gh":
            failed = bool(found.github_error)
            return subprocess.CompletedProcess(
                command, int(failed), json.dumps(found.runs), found.github_error
            )
        if command[0] not in {"npm", "uv"}:
            return real(command, **options)
        found.built.append(command)
        if command[0] == "uv":
            (found.output / WHEEL).write_bytes(b"package")
        elif command[-1] == "build":
            (folder / "client.js").write_text(found.rebuilt_client, encoding="utf-8")
        return subprocess.CompletedProcess(command, int(command[0] == found.fail_on))

    monkeypatch.setattr(checkout_package.subprocess, "run", run)
    programs = {"git": shutil.which("git")}
    monkeypatch.setattr(checkout_package.shutil, "which", lambda name: programs.get(name, name))
    return found


def test_a_tested_commit_is_built_without_a_warning(checkout, capsys):
    assert build_checkout(checkout.folder, checkout.output).name == WHEEL
    assert [command[0] for command in checkout.built] == ["npm", "npm", "uv"]
    assert "Warning" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("runs", "state"),
    [
        ([], "missing"),
        ([{"status": "in_progress", "conclusion": ""}], "in_progress"),
        ([{"status": "completed", "conclusion": "failure"}], "failure"),
    ],
)
def test_an_untested_commit_is_deployed_with_a_warning(checkout, capsys, runs, state):
    checkout.runs = runs
    assert checks_state(checkout.folder, "HEAD") == state
    assert build_checkout(checkout.folder, checkout.output).name == WHEEL
    assert f"have not passed for this commit ({state})" in capsys.readouterr().out


def test_unreachable_github_does_not_block_a_deployment(checkout, capsys):
    checkout.github_error = "no network"
    assert build_checkout(checkout.folder, checkout.output).name == WHEEL
    assert "unknown, no network" in capsys.readouterr().out


def test_uncommitted_changes_are_refused_before_building(checkout):
    (checkout.folder / "client.js").write_text("edited", encoding="utf-8")
    with pytest.raises(ServiceError, match="Commit these changes first"):
        build_checkout(checkout.folder, checkout.output)
    assert checkout.built == []


def test_an_outdated_committed_client_is_refused(checkout):
    checkout.rebuilt_client = "newer"
    with pytest.raises(ServiceError, match="The build changed committed files"):
        build_checkout(checkout.folder, checkout.output)


def test_a_failed_build_stops_the_deployment(checkout):
    checkout.fail_on = "npm"
    with pytest.raises(ServiceError, match="npm --prefix frontend ci failed"):
        build_checkout(checkout.folder, checkout.output)
    assert len(checkout.built) == 1
