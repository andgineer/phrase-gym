import sys

import pytest

from phrase_gym.coach import main as coach_cli


@pytest.mark.parametrize(
    ("options", "selected"),
    [
        ([], None),
        (["--cli", "claude"], "claude"),
        (["--cli", "codex"], "codex"),
        (["--cli", "gemini"], "gemini"),
    ],
)
def test_coach_runs_the_api_worker_with_the_chosen_cli(monkeypatch, options, selected):
    called = []
    monkeypatch.setattr(
        coach_cli, "run_coach", lambda url, once, cli: called.append((url, once, cli))
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["phrase-gym-coach", "--url", "http://127.0.0.1:8941", "--once", *options],
    )
    coach_cli.main()
    assert called == [("http://127.0.0.1:8941", True, selected)]


def test_coach_defaults_to_the_local_server(monkeypatch):
    called = []
    monkeypatch.setattr(
        coach_cli, "run_coach", lambda url, once, cli: called.append((url, once, cli))
    )
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach"])
    coach_cli.main()
    assert called == [("http://127.0.0.1:8000", False, None)]


def test_coach_refuses_an_unknown_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        coach_cli, "run_coach", lambda *args, **kwargs: pytest.fail("Unexpected worker")
    )
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", "--cli", "unsupported"])
    with pytest.raises(SystemExit):
        coach_cli.main()
    assert "invalid choice: 'unsupported'" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["install", "uninstall"])
def test_planned_service_commands_fail_clearly(monkeypatch, capsys, command):
    monkeypatch.setattr(
        coach_cli, "run_coach", lambda *args, **kwargs: pytest.fail("Unexpected worker")
    )
    monkeypatch.setattr(sys, "argv", ["phrase-gym-coach", command])
    with pytest.raises(SystemExit) as error:
        coach_cli.main()
    assert error.value.code == 2
    assert f"{command} is not available yet" in capsys.readouterr().err
