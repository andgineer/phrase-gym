from urllib.parse import urlsplit

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from phrase_gym.contracts.private_origin import tailscale_host

MAX_REQUEST_BYTES = 16 * 1024 * 1024


def trusted_hosts(tailscale_origin: str) -> list[str]:
    hosts = ["127.0.0.1", "localhost", "testserver"]
    if tailscale_origin:
        hosts.append(tailscale_host(tailscale_origin))
    return hosts


def cross_origin_mutation(method: str, headers: dict[bytes, bytes]) -> bool:
    origin = headers.get(b"origin", b"").decode()
    host = headers.get(b"host", b"").decode()
    same_origin = bool(origin) and urlsplit(origin).netloc == host
    return method not in {"GET", "HEAD", "OPTIONS"} and (
        headers.get(b"sec-fetch-site") == b"cross-site" or bool(origin and not same_origin)
    )


def oversized_content_length(headers: dict[bytes, bytes]) -> bool:
    try:
        return int(headers.get(b"content-length", b"0")) > MAX_REQUEST_BYTES
    except ValueError:
        return True


class LocalBoundary:
    def __init__(self, app: ASGIApp, tailscale_origin: str = "") -> None:
        self.app = app
        self.tailscale_origin = tailscale_origin
        self.remote_authority = tailscale_origin.removeprefix("https://")

    def wrong_remote_port(self, host: str) -> bool:
        """TrustedHostMiddleware compares host names only and ignores the port."""
        remote_name = self.remote_authority.partition(":")[0]
        return (
            bool(remote_name)
            and host.partition(":")[0] == remote_name
            and host != self.remote_authority
        )

    def refusal(self, method: str, headers: dict[bytes, bytes]) -> JSONResponse | None:
        origin = headers.get(b"origin", b"").decode()
        host = headers.get(b"host", b"").decode()
        if self.wrong_remote_port(host):
            return JSONResponse({"detail": "Unexpected host"}, 400)
        invalid_remote_origin = (
            bool(origin) and host == self.remote_authority and origin != self.tailscale_origin
        )
        if cross_origin_mutation(method, headers) or invalid_remote_origin:
            return JSONResponse({"detail": "Cross-origin mutations are not allowed"}, 403)
        if oversized_content_length(headers):
            return JSONResponse({"detail": "Request exceeds 16 MiB"}, 413)
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        refused = self.refusal(scope["method"], headers)
        if refused:
            await refused(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_REQUEST_BYTES:
                await JSONResponse({"detail": "Request exceeds 16 MiB"}, 413)(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        consumed = False

        async def replay() -> Message:
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
