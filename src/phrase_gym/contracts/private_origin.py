from urllib.parse import urlsplit


def tailscale_host(origin: str) -> str:
    parsed = urlsplit(origin)
    hostname = parsed.hostname or ""
    try:
        port = parsed.port
    except ValueError:
        port = 0
    # Browsers omit the default port, so an origin that spells it out would never match.
    authority = hostname if port is None else f"{hostname}:{port}"
    if (
        parsed.scheme != "https"
        or not hostname.endswith(".ts.net")
        or port in {0, 443}
        or parsed.netloc != authority
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Tailscale origin must be https://<machine>.<tailnet>.ts.net, "
            "with a port only when it is not 443",
        )
    return hostname
