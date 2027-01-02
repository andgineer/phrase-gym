import json
from typing import Any
from urllib.parse import urlsplit

from phrase_gym.contracts.private_origin import tailscale_host
from phrase_gym.deploy.remote_host import RemoteHost
from phrase_gym.deploy.service import ServiceError

DEFAULT_HTTPS_PORT = 443


def machine_origin(host: RemoteHost, https_port: int) -> str:
    status = json.loads(host.capture("tailscale status --json"))
    if status.get("BackendState") != "Running":
        raise ServiceError("Tailscale is not connected on the server; run sudo tailscale up there.")
    name = status["Self"]["DNSName"].rstrip(".")
    origin = f"https://{name}" + ("" if https_port == DEFAULT_HTTPS_PORT else f":{https_port}")
    try:
        tailscale_host(origin)
    except ValueError as error:
        raise ServiceError(f"{origin}: {error}") from error
    return origin


def require_free_route(config: dict[str, Any], origin: str, https_port: int, port: int) -> None:
    address = f"{tailscale_host(origin)}:{https_port}"
    if config.get("AllowFunnel", {}).get(address):
        raise ServiceError(f"{address} is public through Tailscale Funnel; turn Funnel off first.")
    handlers = config.get("Web", {}).get(address, {}).get("Handlers", {})
    used = str(https_port) in config.get("TCP", {})
    if used and handlers != {"/": {"Proxy": f"http://127.0.0.1:{port}"}}:
        raise ServiceError(
            f"Another app already uses {address}; choose a free port with --https-port.",
        )


def check_route(host: RemoteHost, origin: str, https_port: int, port: int) -> None:
    config = json.loads(host.capture("tailscale serve status --json"))
    require_free_route(config or {}, origin, https_port, port)


def publish_route(host: RemoteHost, origin: str, port: int) -> None:
    https_port = urlsplit(origin).port or DEFAULT_HTTPS_PORT
    host.run(
        f"sudo tailscale serve --bg --yes --https={https_port} http://127.0.0.1:{port} >/dev/null",
    )
