import sys

import pytest

from phrase_gym.coach import main as coach_cli
from phrase_gym.coach import worker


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


class Stop(Exception):
    pass


def test_coach_waits_on_the_server_and_reports_a_lost_connection_once(monkeypatch, capsys):
    outcomes = [OSError("refused"), OSError("refused"), False, True, Stop()]
    waits = []
    sleeps = []

    def process(api, preparer, speech, wait):
        waits.append(wait)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(worker, "process_once", process)
    monkeypatch.setattr(worker.time, "sleep", sleeps.append)
    with pytest.raises(Stop):
        worker.run_coach("http://127.0.0.1:8941")
    wait = worker.WAIT_SECONDS
    assert waits == [wait, 0, 0, wait, wait]
    assert sleeps == [worker.RETRY_SECONDS] * 2
    assert capsys.readouterr().out.splitlines() == [
        "Coach is waiting for work from Phrase Gym at http://127.0.0.1:8941.",
        "Coach cannot reach Phrase Gym: refused; retrying every 2 s.",
        "Coach reconnected to Phrase Gym.",
    ]


def test_an_idle_coach_keeps_one_claim_open_with_a_longer_read_timeout(monkeypatch):
    opened = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, *args):
            return b"null"

    def urlopen(request, timeout):
        opened.append((request.full_url, timeout))
        return Response()

    monkeypatch.setattr(worker.urllib.request, "urlopen", urlopen)
    api = worker.CoachApi("http://127.0.0.1:8941")
    assert worker.claim(api, worker.WAIT_SECONDS) is None
    assert worker.claim(api, 0) is None
    assert opened == [
        (
            f"http://127.0.0.1:8941/api/imports/coach/next?wait={worker.WAIT_SECONDS}",
            worker.WAIT_SECONDS + worker.REQUEST_SECONDS,
        ),
        ("http://127.0.0.1:8941/api/imports/coach/next", worker.REQUEST_SECONDS),
    ]
