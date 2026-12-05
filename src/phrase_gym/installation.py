import json
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from urllib.parse import unquote, urlparse

from phrase_gym.__about__ import __version__

DISTRIBUTION = "phrase-gym"


def source_checkout() -> Path | None:
    try:
        direct_url = distribution(DISTRIBUTION).read_text("direct_url.json")
    except PackageNotFoundError:
        return None
    if not direct_url:
        return None
    origin = json.loads(direct_url)
    if not origin.get("dir_info", {}).get("editable"):
        return None
    return Path(unquote(urlparse(origin.get("url", "")).path))


def version_text(command: str) -> str:
    checkout = source_checkout()
    origin = f" (source checkout {checkout})" if checkout else ""
    return f"{command} {__version__}{origin}"
