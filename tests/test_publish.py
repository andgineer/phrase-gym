import pytest

from phrase_gym.deploy.service import ServiceError
from scripts import publish


@pytest.fixture
def github(monkeypatch):
    """Plays back test-run states; the clock advances only while waiting."""
    clock = [0.0]
    states: list[str | ServiceError] = []

    def state(_root, commit):
        assert commit == "abc"
        found = states.pop(0) if len(states) > 1 else states[0]
        if isinstance(found, ServiceError):
            raise found
        return found

    monkeypatch.setattr(publish, "checks_state", state)
    monkeypatch.setattr(publish.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        publish.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    return states, clock


def test_a_tested_commit_is_published_without_waiting(github):
    states, clock = github
    states.append("success")
    publish.wait_for_checks("abc")
    assert clock[0] == 0


def test_publishing_waits_for_running_tests_and_survives_a_failed_lookup(github):
    states, clock = github
    states.extend(["missing", "queued", ServiceError("HTTP 502"), "in_progress", "success"])
    publish.wait_for_checks("abc")
    assert clock[0] == 4 * publish.POLL_SECONDS


@pytest.mark.parametrize("state", ["failure", "cancelled"])
def test_failed_tests_stop_publishing_at_once(github, state):
    states, clock = github
    states.append(state)
    with pytest.raises(RuntimeError, match=f"did not pass \\({state}\\)"):
        publish.wait_for_checks("abc")
    assert clock[0] == 0


@pytest.mark.parametrize(
    ("state", "limit"),
    [("missing", publish.MISSING_SECONDS), ("queued", publish.WAIT_SECONDS)],
)
def test_waiting_ends_without_publishing(github, state, limit):
    states, clock = github
    states.append(state)
    with pytest.raises(RuntimeError, match="Not published"):
        publish.wait_for_checks("abc")
    assert clock[0] == limit


def built(folder, version):
    for name in (f"phrase_gym-{version}.tar.gz", f"phrase_gym-{version}-py3-none-any.whl"):
        (folder / name).write_bytes(b"")


def test_the_tagged_version_is_published(tmp_path):
    built(tmp_path, "1.0.2")
    publish.require_version("v1.0.2", tmp_path)


@pytest.mark.parametrize("version", ["1.0.1", "1.0.2+gabc1234", "0.0+gabc1234"])
def test_files_of_another_version_are_not_published(tmp_path, version):
    built(tmp_path, version)
    with pytest.raises(RuntimeError, match="does not match the built files"):
        publish.require_version("v1.0.2", tmp_path)


@pytest.mark.parametrize("tag", ["v0.1", "0.1.0", "v0.1.0-rc1"])
def test_a_tag_that_is_not_a_release_is_not_published(tmp_path, tag):
    built(tmp_path, tag.removeprefix("v"))
    with pytest.raises(RuntimeError, match="require vMAJOR.MINOR.PATCH"):
        publish.require_version(tag, tmp_path)
