import mimetypes
import os
import shutil
import struct
from pathlib import Path
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server import app

FRONTEND = Path(__file__).parents[1] / "frontend"


@pytest.fixture
def installed_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Vite copies public assets beside index.html in the packaged static directory.
    static = tmp_path / "static"
    shutil.copytree(FRONTEND / "public", static)
    shutil.copyfile(FRONTEND / "index.html", static / "index.html")
    monkeypatch.setattr(app, "__file__", str(tmp_path / "app.py"))
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(tmp_path / "data"))
    mimetypes.add_type("text/plain", ".webmanifest")
    with TestClient(app.create_app()) as client:
        yield client


def test_packaged_manifest_and_icons_are_served(installed_client: TestClient):
    response = installed_client.get("/manifest.webmanifest")
    assert response.headers["content-type"] == "application/manifest+json"
    manifest = response.json()
    assert manifest == {
        "name": "Phrase Gym",
        "short_name": "Phrase Gym",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#f7f4ec",
        "theme_color": "#f7f4ec",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {
                "src": "/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [{"name": "Coach", "url": "/#coach"}],
    }
    for size in (180, 192, 512):
        icon = installed_client.get(f"/icon-{size}.png")
        assert icon.headers["content-type"] == "image/png"
        assert icon.content[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", icon.content[16:24]) == (size, size)
    favicon = installed_client.get("/icon.svg")
    assert favicon.headers["content-type"] == "image/svg+xml"
    assert ElementTree.fromstring(favicon.content).tag == "{http://www.w3.org/2000/svg}svg"


def test_packaged_index_links_installation_assets(installed_client: TestClient):
    html = installed_client.get("/").text
    for snippet in (
        'name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"',
        'name="theme-color" content="#f7f4ec"',
        'name="apple-mobile-web-app-capable" content="yes"',
        'name="apple-mobile-web-app-title" content="Phrase Gym"',
        'rel="manifest" href="/manifest.webmanifest"',
        'rel="apple-touch-icon" sizes="180x180" href="/icon-180.png"',
        'rel="icon" href="/icon.svg"',
    ):
        assert snippet in html


def test_only_files_named_by_their_content_are_kept_forever(
    installed_client: TestClient, tmp_path: Path
):
    assets = tmp_path / "static" / "assets"
    assets.mkdir()
    (assets / "index-a1b2c3d4.js").write_text("export {}", encoding="utf-8")
    asset = installed_client.get("/assets/index-a1b2c3d4.js")
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
    for path in ("/", "/manifest.webmanifest", "/icon.svg"):
        assert "cache-control" not in installed_client.get(path).headers
    missing = installed_client.get("/assets/index-gone.js")
    assert missing.status_code == 404
    assert "cache-control" not in missing.headers


def test_a_page_is_unchanged_only_when_its_content_is(installed_client: TestClient, tmp_path: Path):
    index = tmp_path / "static" / "index.html"
    earlier = index.read_text(encoding="utf-8")
    index.write_text(earlier.replace("Phrase Gym", "Newer build"), encoding="utf-8")
    newer = installed_client.get("/")
    held = {
        "if-none-match": newer.headers["etag"],
        "if-modified-since": newer.headers["last-modified"],
    }
    assert installed_client.get("/", headers=held).status_code == 304

    index.write_text(earlier, encoding="utf-8")
    os.utime(index, (1_600_000_000, 1_600_000_000))
    rolled_back = installed_client.get("/", headers=held)
    assert rolled_back.status_code == 200
    assert rolled_back.text == earlier

    os.utime(index)
    unchanged = installed_client.get("/", headers={"if-none-match": rolled_back.headers["etag"]})
    assert unchanged.status_code == 304
    assert unchanged.headers["etag"] == rolled_back.headers["etag"]
