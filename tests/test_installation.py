import json
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from phrase_gym import installation
from phrase_gym.__about__ import __version__
from phrase_gym.coach import main as coach_cli
from phrase_gym.installation import source_checkout, version_text
from phrase_gym.server import main as server_cli


class Distribution:
    def __init__(self, direct_url: dict | None):
        self.direct_url = direct_url

    def read_text(self, name: str) -> str | None:
        assert name == "direct_url.json"
        return None if self.direct_url is None else json.dumps(self.direct_url)


@pytest.mark.parametrize(
    ("direct_url", "checkout"),
    [
        (
            {"url": "file:///src/phrase-gym", "dir_info": {"editable": True}},
            Path("/src/phrase-gym"),
        ),
        (
            {"url": "file:///src/phrase%20gym", "dir_info": {"editable": True}},
            Path("/src/phrase gym"),
        ),
        ({"url": "file:///src/phrase-gym", "dir_info": {}}, None),
        ({"url": "file:///w/phrase_gym-0.3.0-py3-none-any.whl", "archive_info": {}}, None),
        (None, None),
    ],
)
def test_only_an_editable_install_counts_as_a_source_checkout(monkeypatch, direct_url, checkout):
    monkeypatch.setattr(installation, "distribution", lambda name: Distribution(direct_url))
    assert source_checkout() == checkout


def test_a_missing_distribution_is_not_a_source_checkout(monkeypatch):
    def missing(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(installation, "distribution", missing)
    assert source_checkout() is None


def test_the_version_names_a_source_checkout_only_when_running_from_one(monkeypatch):
    monkeypatch.setattr(installation, "source_checkout", lambda: None)
    assert version_text("phrase-gym") == f"phrase-gym {__version__}"
    monkeypatch.setattr(installation, "source_checkout", lambda: Path("/src/phrase-gym"))
    assert (
        version_text("phrase-gym")
        == f"phrase-gym {__version__} (source checkout {Path('/src/phrase-gym')})"
    )


@pytest.mark.parametrize(
    ("command", "cli"), [("phrase-gym", server_cli), ("phrase-gym-coach", coach_cli)]
)
def test_both_commands_print_their_version_on_one_line(monkeypatch, capsys, command, cli):
    checkout = Path("/a/long/path/to/a/source/checkout/of/the/phrase-gym/repository")
    monkeypatch.setattr(installation, "source_checkout", lambda: checkout)
    monkeypatch.setenv("COLUMNS", "40")
    monkeypatch.setattr(sys, "argv", [command, "--version"])
    with pytest.raises(SystemExit) as exit_:
        cli.main()
    assert exit_.value.code == 0
    assert capsys.readouterr().out == f"{command} {__version__} (source checkout {checkout})\n"
