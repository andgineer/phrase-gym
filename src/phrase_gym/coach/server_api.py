import http.client
import json
import socket
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from phrase_gym.contracts.private_origin import tailscale_host

MAX_TCP_PORT = 65_535
REQUEST_SECONDS = 90
KEEPALIVE_IDLE_SECONDS = 60
KEEPALIVE_INTERVAL_SECONDS = 15
KEEPALIVE_PROBES = 4


def keep_alive(connection: socket.socket) -> None:
    """A laptop that slept would otherwise wait a day on a claim the server already dropped."""
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    # macOS calls the idle time TCP_KEEPALIVE; Linux and Windows call it TCP_KEEPIDLE.
    idle = getattr(socket, "TCP_KEEPIDLE", None) or getattr(socket, "TCP_KEEPALIVE", None)
    for option, value in (
        (idle, KEEPALIVE_IDLE_SECONDS),
        (getattr(socket, "TCP_KEEPINTVL", None), KEEPALIVE_INTERVAL_SECONDS),
        (getattr(socket, "TCP_KEEPCNT", None), KEEPALIVE_PROBES),
    ):
        if option is not None:
            connection.setsockopt(socket.IPPROTO_TCP, option, value)


class KeepAliveConnection(http.client.HTTPSConnection):
    def connect(self) -> None:
        super().connect()
        keep_alive(self.sock)


class KeepAliveHandler(urllib.request.HTTPSHandler):
    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(KeepAliveConnection, req)


def loopback_url(base_url: str) -> str | None:
    parsed = urlsplit(base_url)
    try:
        port = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost"}
        or parsed.username is not None
        or parsed.password is not None
        or port is None
        or not 1 <= port <= MAX_TCP_PORT
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        return None
    return f"http://{parsed.hostname}:{port}"


def server_url(base_url: str) -> str:
    local = loopback_url(base_url)
    if local:
        return local
    origin = base_url.removesuffix("/")
    try:
        tailscale_host(origin)
    except ValueError as error:
        raise ValueError(
            "Coach requires a loopback Phrase Gym URL such as http://127.0.0.1:8000 "
            "or its private https://<machine>.<tailnet>.ts.net address",
        ) from error
    return origin


class CoachApi:
    def __init__(self, base_url: str):
        self.base_url = server_url(base_url)
        self.opener = urllib.request.build_opener(KeepAliveHandler())

    def post(
        self,
        path: str,
        payload: dict[str, object] | None = None,
        wait: int = 0,
    ) -> Any:
        body = json.dumps(payload or {}).encode()
        request = urllib.request.Request(  # noqa: S310
            f"{self.base_url}/api/imports/{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.opener.open(request, timeout=wait + REQUEST_SECONDS) as response:
            return json.load(response)
