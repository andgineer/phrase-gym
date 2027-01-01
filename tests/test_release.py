from pathlib import Path

import pytest

from scripts import release


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    responses = {
        ("status", "--porcelain"): "",
        ("branch", "--show-current"): "main",
        ("rev-parse", "HEAD"): "abc123",
        ("rev-parse", "origin/main"): "abc123",
        ("rev-parse", "--short=7", "HEAD"): "abc123",
        ("tag", "--list"): "v0.9.0\nv0.10.0\nv0.2.0\nunrelated\nv99.0.0-rc1",
    }
    commands: list[tuple[str, ...]] = []

    def git(*args: str) -> str:
        commands.append(("git", *args))
        return responses.get(args, "")

    monkeypatch.setattr(release, "git", git)
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    return responses, commands


@pytest.mark.parametrize(
    ("kind", "expected"), [("release", "3.0.0"), ("feature", "2.5.0"), ("bug", "2.4.10")]
)
def test_semantic_version_increments(kind: str, expected: str) -> None:
    assert release.next_version("2.4.9", kind) == expected


def test_invalid_increment_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown"):
        release.next_version("1.0.0", "typo")


def test_declining_release_creates_and_pushes_no_tag(repository, monkeypatch) -> None:
    _, commands = repository
    monkeypatch.setattr("builtins.input", lambda _: "no")
    release.release("bug")
    assert not any(command[1] == "push" or "-a" in command for command in commands)


def test_release_only_tags_the_tested_commit_and_pushes_the_tag(repository) -> None:
    _, commands = repository
    release.release("bug")
    assert commands[-2:] == [
        ("git", "tag", "-a", "v0.10.1", "-m", "Release 0.10.1"),
        ("git", "push", "origin", "refs/tags/v0.10.1"),
    ]
    assert not any(command[1] in {"add", "commit"} for command in commands)


def test_a_released_commit_gets_no_second_version(repository) -> None:
    responses, commands = repository
    responses["tag", "--points-at", "HEAD"] = "v0.10.0"
    with pytest.raises(RuntimeError, match="already released as 0.10.0"):
        release.release("bug")
    assert not any(command[1] == "push" for command in commands)


@pytest.mark.parametrize(
    ("command", "response", "message"),
    [
        (("status", "--porcelain"), " M file", "Commit and push"),
        (("branch", "--show-current"), "feature", "from main"),
        (("rev-parse", "origin/main"), "behind", "match origin/main"),
    ],
)
def test_dirty_diverged_or_non_main_tree_cannot_release(repository, command, response, message):
    responses, commands = repository
    responses[command] = response
    with pytest.raises(RuntimeError, match=message):
        release.release("bug")
    assert not any(command[:2] == ("git", "push") for command in commands)


def test_dry_run_has_no_writes_fetch_or_push(repository, capsys) -> None:
    _, commands = repository
    release.release("feature", dry_run=True)
    assert "0.10.0 -> 0.11.0 (v0.11.0)" in capsys.readouterr().out
    assert all(command[1] in {"status", "branch", "rev-parse", "tag"} for command in commands)


def test_short_tag_helper_pushes_the_shortened_tag(repository) -> None:
    _, commands = repository
    release.release("feature", short_tag=True)
    assert commands[-1] == ("git", "push", "origin", "refs/tags/v0.11")


def test_snapshot_is_not_a_published_release(repository, capsys) -> None:
    _, commands = repository
    release.release("ss")
    assert capsys.readouterr().out.strip() == "0.10.0+gabc123"
    assert not any(command[1] == "push" for command in commands)
