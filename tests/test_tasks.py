from pathlib import Path

import pytest
from invoke import Context, Result

import tasks


def test_documentation_rendering_uses_each_language_source_without_injected_pages(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    docs = Path("docs")
    (docs / "src/en").mkdir(parents=True)
    (docs / "src/de").mkdir()
    (docs / "mkdocs.yml").write_text(
        "docs_dir: src/LANGUAGE\nsite_dir: SITE_DIR\n", encoding="utf-8"
    )
    (docs / "src/en/index.md").write_text("English overview", encoding="utf-8")
    (docs / "src/de/index.md").write_text("Other overview", encoding="utf-8")
    (docs / "src/en/importing-phrases.md").write_text("Import guide", encoding="utf-8")
    (docs / "src/de/reference.md").write_text("Localized reference", encoding="utf-8")
    (docs / "src/en/backup-and-restore.md").write_text("Backup guide", encoding="utf-8")
    stale = Path("build/docs/src/en/development.md")
    stale.parent.mkdir(parents=True)
    stale.write_text("Stale development page", encoding="utf-8")
    with tasks.docs_rendered("en") as config:
        assert "site_dir: site\n" in config.read_text(encoding="utf-8")
        assert not stale.exists()
        assert (
            Path("build/docs/src/en/backup-and-restore.md").read_text(encoding="utf-8")
            == "Backup guide"
        )
        assert (
            Path("build/docs/src/en/importing-phrases.md").read_text(encoding="utf-8")
            == "Import guide"
        )
    with tasks.docs_rendered("de") as config:
        assert "site_dir: site/de\n" in config.read_text(encoding="utf-8")
        assert (
            Path("build/docs/src/de/reference.md").read_text(encoding="utf-8")
            == "Localized reference"
        )
        assert not Path("build/docs/src/de/importing-phrases.md").exists()
        assert not Path("build/docs/src/de/development.md").exists()
    assert (docs / "mkdocs.yml").read_text(encoding="utf-8").endswith("site_dir: SITE_DIR\n")
    assert Path("build/docs/src/en/index.md").read_text(encoding="utf-8") == "English overview"


def test_docs_share_images_and_preserve_localized_pages_and_urls(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    docs = Path("docs")
    images = docs / "common/images"
    images.mkdir(parents=True)
    (images / "cue.png").write_bytes(b"shared screenshot")
    (docs / "common/index.md").write_text("Shared snippet", encoding="utf-8")
    (docs / "common/fragment.md").write_text("Included text", encoding="utf-8")
    (docs / "mkdocs.yml").write_text(
        "site_url: https://example.org/phrase-gym/SITE_PREFIX\n"
        "site_dir: SITE_DIR\ntheme:\n  language: LANGUAGE\n",
        encoding="utf-8",
    )
    for language, prefix, output in [("en", "", "site"), ("ru", "ru/", "site/ru")]:
        source = docs / "src" / language
        source.mkdir(parents=True)
        (source / "index.md").write_text(language, encoding="utf-8")
        with tasks.docs_rendered(language) as config:
            rendered = config.read_text(encoding="utf-8")
            assert f"site_url: https://example.org/phrase-gym/{prefix}\n" in rendered
            assert f"site_dir: {output}\n" in rendered
            assert f"language: {language}\n" in rendered
            staged = config.parent / "src" / language
            assert (staged / "images/cue.png").read_bytes() == b"shared screenshot"
            assert (staged / "index.md").read_text(encoding="utf-8") == language
            assert not (staged / "fragment.md").exists()
            assert not (source / "images").exists()


def test_scaffold_commands_remain_available() -> None:
    assert {
        "version",
        "ver-release",
        "ver-feature",
        "ver-bug",
        "pre",
        "reqs",
        "uv",
        "docs-en",
        "docs-ru",
        "build-docs",
        "build",
        "build-frontend",
        "run",
        "test",
    } <= set(tasks.namespace.task_names)


@pytest.mark.parametrize("build", [False, True])
def test_server_builds_frontend_only_when_requested(monkeypatch, build):
    monkeypatch.setattr(tasks, "existing_tailscale_origin", lambda _context: "")
    commands = []
    context = Context()
    monkeypatch.setattr(context, "run", commands.append)
    tasks.run(context, build=build)
    assert commands == (
        ["npm --prefix frontend run build", "uv run phrase-gym run"]
        if build
        else ["uv run phrase-gym run"]
    )


def test_plain_run_reuses_private_access_without_reconfiguring_tailscale(monkeypatch):
    monkeypatch.setattr(
        tasks, "existing_tailscale_origin", lambda _context: "https://macbook.example.ts.net"
    )
    commands = []
    context = Context()
    monkeypatch.setattr(context, "run", commands.append)
    tasks.run(context)
    assert commands == ["uv run phrase-gym run --tailscale-origin https://macbook.example.ts.net"]


def test_distribution_build_includes_the_client(monkeypatch):
    commands = []
    context = Context()
    monkeypatch.setattr(context, "run", commands.append)
    tasks.build(context)
    assert commands == ["npm --prefix frontend ci", "npm --prefix frontend run build", "uv build"]


def test_tailscale_run_routes_to_loopback_and_allows_only_the_machine_origin(monkeypatch):
    commands = []
    context = Context()

    def execute(command, **_kwargs):
        commands.append(command)
        return Result(stdout='{"Self":{"DNSName":"macbook.example.ts.net."}}')

    monkeypatch.setattr(context, "run", execute)
    tasks.run(context, tailscale=True)
    assert commands == [
        "tailscale status --json",
        "tailscale serve --bg --yes http://127.0.0.1:8000",
        "uv run phrase-gym run --tailscale-origin https://macbook.example.ts.net",
    ]


def test_size_check_includes_nested_modules_but_excludes_generated_code(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = Path("frontend/src/composables")
    source.mkdir(parents=True)
    (source / "api.generated.ts").write_text("line\n" * 301, encoding="utf-8")
    tasks.check_sizes(Context())
    (source / "useLarge.ts").write_text("line\n" * 301, encoding="utf-8")
    with pytest.raises(SystemExit, match="useLarge.ts: 301 lines"):
        tasks.check_sizes(Context())
