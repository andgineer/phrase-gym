"""Regenerates the learning-language catalog from Piper's voice list at one pinned commit."""

import hashlib
import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPOSITORY = "https://huggingface.co/rhasspy/piper-voices"
API = "https://huggingface.co/api/models/rhasspy/piper-voices"
REVISION = "a71e68ee0ba811eb9dccd018bcc7c824aaf3ac3e"
CATALOG = Path("src/phrase_gym/contracts/learning_languages.json")
QUALITY = ("medium", "high", "low", "x_low")
# English and German keep the voices learners already downloaded.
KEPT = {
    "en": {
        "name": "en_US-ljspeech-medium",
        "folder": "ljspeech-medium",
        "revision": "v1.0.0",
        "source": "en/en_US/ljspeech/medium",
        "locale": "en-US",
        "model_sha256": "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
        "model_size": 63_531_379,
        "config_sha256": "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
        "config_size": 4_972,
    },
    "de": {
        "name": "de_DE-thorsten-medium",
        "folder": "thorsten-medium",
        "revision": "v1.0.0",
        "source": "de/de_DE/thorsten/medium",
        "locale": "de-DE",
        "model_sha256": "7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819",
        "model_size": 63_201_294,
        "config_sha256": "974adee790533adb273a1ac88f49027d2a1b8f0f2cf4905954a4791e79264e85",
        "config_size": 4_819,
    },
}


def fetch(url: str) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(url)
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - https only
        return response.read()


def ranked(voices: list[dict[str, Any]], family: str) -> list[dict[str, Any]]:
    def rank(voice: dict[str, Any]) -> tuple[int, bool, bool, str]:
        return (
            QUALITY.index(voice["quality"]),
            voice["num_speakers"] != 1,
            voice["language"]["region"] != family.upper(),
            voice["key"],
        )

    return sorted(voices, key=rank)


def pinned(voice: dict[str, Any]) -> dict[str, Any] | None:
    """The voice's pinned files, or None when Coach's espeak-only Piper runtime cannot speak it."""
    model_path = next(path for path in voice["files"] if path.endswith(".onnx"))
    source = model_path.rsplit("/", 1)[0]
    config = fetch(f"{REPOSITORY}/resolve/{REVISION}/{urllib.parse.quote(model_path)}.json")
    settings = json.loads(config)
    locale = voice["language"]["code"].replace("_", "-")
    if settings.get("phoneme_type", "espeak") != "espeak":
        return None
    if settings["language"]["code"].replace("_", "-") != locale:
        raise ValueError(f"{voice['key']} configures another locale")
    tree = json.loads(fetch(f"{API}/tree/{REVISION}/{urllib.parse.quote(source)}"))
    model = next(item for item in tree if item["path"] == model_path)
    return {
        "name": voice["key"],
        "folder": voice["key"],
        "revision": REVISION,
        "source": source,
        "locale": locale,
        "model_sha256": model["lfs"]["oid"],
        "model_size": model["lfs"]["size"],
        "config_sha256": hashlib.sha256(config).hexdigest(),
        "config_size": len(config),
    }


def main() -> None:
    listing = json.loads(fetch(f"{REPOSITORY}/resolve/{REVISION}/voices.json"))
    families: dict[str, list[dict[str, Any]]] = {}
    for voice in listing.values():
        families.setdefault(voice["language"]["family"], []).append(voice)
    catalog = {}
    for family, voices in sorted(families.items()):
        name = voices[0]["language"]["name_english"]
        voice = KEPT.get(family) or next(
            (found for item in ranked(voices, family) if (found := pinned(item))),
            None,
        )
        if voice is None:
            print(family, name, "has no espeak voice and is left out", flush=True)
            continue
        catalog[family] = {"name": name, "voice": voice}
        print(family, name, voice["name"], flush=True)
    CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
