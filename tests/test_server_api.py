import socket

from phrase_gym.coach.server_api import CoachApi, KeepAliveHandler, keep_alive


def test_a_dead_connection_is_noticed_within_minutes():
    with socket.socket() as connection:
        keep_alive(connection)
        assert connection.getsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE)
        idle = getattr(socket, "TCP_KEEPIDLE", None) or socket.TCP_KEEPALIVE
        assert connection.getsockopt(socket.IPPROTO_TCP, idle) == 60


def test_private_connections_use_keepalive():
    api = CoachApi("https://server.example.ts.net:8443")
    handlers = api.opener.handle_open["https"]
    assert [type(handler) for handler in handlers] == [KeepAliveHandler]
