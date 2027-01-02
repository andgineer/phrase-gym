import sys

import pytest

from phrase_gym.deploy.service import ServiceError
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


def test_deploy_passes_the_destination_and_ports(monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "deploy_server", lambda args: f"{args.host} {args.https_port} {args.port}"
    )
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "deploy", "ubuntu@vm", "--https-port", "9443"])
    cli.main()
    assert capsys.readouterr().out == "ubuntu@vm 9443 8020\n"


def test_restore_needs_only_the_server(monkeypatch, capsys):
    monkeypatch.setattr(cli, "restore_server", lambda args: str(sorted(vars(args).items())))
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "restore", "ubuntu@vm"])
    cli.main()
    assert capsys.readouterr().out == (
        "[('command', 'restore'), ('date', None), ('host', 'ubuntu@vm'), ('https_port', 8443), "
        "('port', 8020), ('ref', None), ('replace_library', False), ('source', None), "
        "('wheel', None)]\n"
    )


def test_a_failed_deploy_explains_itself_and_exits_with_an_error(monkeypatch):
    def fail(args):
        raise ServiceError("ubuntu@vm: exit code 255; see above.")

    monkeypatch.setattr(cli, "deploy_server", fail)
    monkeypatch.setattr(sys, "argv", ["phrase-gym", "deploy", "ubuntu@vm"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == "phrase-gym deploy: ubuntu@vm: exit code 255; see above."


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
