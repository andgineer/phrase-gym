import sys

import pytest

from phrase_gym.server import main as cli


def test_run_dispatches_loopback_and_data_dir(monkeypatch, tmp_path, capsys):
    called = []
    monkeypatch.setattr(cli.uvicorn, "run", lambda *args, **kwargs: called.append((args, kwargs)))
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "run", "--data-dir", str(tmp_path)])
    cli.main()
    assert called == [
        (
            ("phrase_gym.server.app:create_app",),
            {
                "factory": True,
                "host": "127.0.0.1",
                "port": 8000,
                "timeout_graceful_shutdown": cli.SHUTDOWN_SECONDS,
            },
        )
    ]
    assert capsys.readouterr().out == (
        f"Phrase Gym data folder: {tmp_path} (database phrase-gym.sqlite3)\n"
    )


def test_deploy_fails_clearly(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "deploy"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert "deploy is not available yet" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["coach", "install-coach", "uninstall-coach"])
def test_coach_commands_belong_to_the_coach_command(monkeypatch, capsys, command):
    monkeypatch.setattr(sys, "argv", ["phrase-gym", command])
    with pytest.raises(SystemExit):
        cli.main()
    assert f"invalid choice: '{command}'" in capsys.readouterr().err


def test_non_loopback_host_is_rejected(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "run", "--host", "0.0.0.0"])
    with pytest.raises(SystemExit):
        cli.main()
    assert "only listens on loopback" in capsys.readouterr().err
