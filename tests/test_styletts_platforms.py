import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from phrase_gym.coach import speech_platform, styletts_runtime
from phrase_gym.coach.bounded_process import ProcessResult
from phrase_gym.coach.paths import runtime_python
from phrase_gym.coach.styletts_runtime import MANIFEST, StyleTTSRuntime, child_environment

BUILDS = {"macos-arm64", "linux-x86_64", "linux-aarch64", "windows-x86_64"}


@pytest.mark.parametrize(
    ("system", "interpreter", "python", "libc", "build"),
    [
        ("linux", "linux-x86_64", (3, 13), ("glibc", "2.28"), "linux-x86_64"),
        ("linux", "linux-aarch64", (3, 13), ("glibc", "2.41"), "linux-aarch64"),
        ("linux", "linux-x86_64", (3, 13), ("glibc", "2.27"), None),
        ("linux", "linux-x86_64", (3, 13), ("", ""), None),
        ("linux", "linux-riscv64", (3, 13), ("glibc", "2.41"), None),
        ("linux", "linux-x86_64", (3, 14), ("glibc", "2.41"), None),
        ("win32", "win-amd64", (3, 13), ("", ""), "windows-x86_64"),
        ("win32", "win-arm64", (3, 13), ("", ""), None),
        ("darwin", "macosx-15.0-x86_64", (3, 13), ("", ""), None),
    ],
)
def test_serbian_build_follows_the_interpreter(
    monkeypatch, system, interpreter, python, libc, build
):
    monkeypatch.setattr(speech_platform.sys, "platform", system)
    monkeypatch.setattr(speech_platform.sys, "version_info", python)
    monkeypatch.setattr(speech_platform.sysconfig, "get_platform", lambda: interpreter)
    monkeypatch.setattr(speech_platform.platform, "libc_ver", lambda: libc)
    monkeypatch.setattr(speech_platform.platform, "machine", lambda: "x86_64")
    assert speech_platform.styletts_build() == build


def test_apple_silicon_uses_the_macos_build(monkeypatch):
    monkeypatch.setattr(speech_platform, "supports_native_speech", lambda: True)
    assert speech_platform.styletts_build() == "macos-arm64"


def test_every_compiled_package_is_pinned_for_every_build():
    packages = json.loads(MANIFEST.read_text(encoding="utf-8"))
    compiled = {name: set(item["builds"]) for name, item in packages.items() if "builds" in item}
    # Only Windows terminals need colorama.
    assert compiled.pop("colorama") == {"windows-x86_64"}
    assert "torch" in compiled and all(builds == BUILDS for builds in compiled.values())
    for name, item in packages.items():
        assert "builds" in item or item["url"].endswith(("-none-any.whl", ".tar.gz")), name


@pytest.mark.parametrize("build", sorted(BUILDS))
def test_runtime_installs_only_the_files_of_this_platform(tmp_path, monkeypatch, build):
    def pin(name, **extra):
        digest = hashlib.sha256(name.encode()).hexdigest()
        url = f"https://example.test/{name}"
        return {"url": url, "size": len(name), "sha256": digest, **extra}

    manifest = tmp_path / "wheels.json"
    manifest.write_text(
        json.dumps(
            {
                "anywhere": pin("anywhere.whl", version="1"),
                "torch": {
                    "version": "2",
                    "builds": {each: pin(f"torch-2%2B{each}.whl") for each in BUILDS}
                    | {"linux-x86_64": pin("torch-2%2Blinux-x86_64.whl", version="2+cpu")},
                },
                "colorama": {"version": "3", "builds": {"windows-x86_64": pin("colorama.whl")}},
            }
        ),
        encoding="utf-8",
    )
    installed, versions = [], []

    async def launch(_program, args, **_kwargs):
        if "venv" in args:
            executable = runtime_python(Path(args[-1]))
            executable.parent.mkdir(parents=True)
            executable.touch()
        if "install" in args:
            installed.extend(Path(arg).name for arg in args if arg.endswith(".whl"))
        if "-c" in args:
            versions.append(json.loads(args[-1]))
        return ProcessResult(0, b"", b"")

    monkeypatch.setattr(styletts_runtime, "run_bounded", launch)
    monkeypatch.setattr(styletts_runtime, "styletts_build", lambda: build)
    fetch = lambda file, path: path.write_bytes(file.url.rsplit("/", 1)[1].encode())  # noqa: E731
    asyncio.run(StyleTTSRuntime(tmp_path / "runtime", manifest, fetch).provide())

    windows = build == "windows-x86_64"
    assert installed == [
        "anywhere.whl",
        f"torch-2+{build}.whl",
        *(["colorama.whl"] if windows else []),
    ]
    assert versions == [
        {"anywhere": "1", "torch": "2+cpu" if build == "linux-x86_64" else "2"}
        | ({"colorama": "3"} if windows else {})
    ]


def test_windows_child_gets_the_system_root_but_no_other_variables(tmp_path, monkeypatch):
    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    monkeypatch.setenv("SECRET", "excluded")
    monkeypatch.setattr(styletts_runtime.sys, "platform", "linux")
    assert "SYSTEMROOT" not in child_environment(tmp_path)
    monkeypatch.setattr(styletts_runtime.sys, "platform", "win32")
    environment = child_environment(tmp_path)
    assert environment["SYSTEMROOT"] == r"C:\Windows"
    assert environment["TEMP"] == environment["USERPROFILE"] == str(tmp_path)
    assert "SECRET" not in environment
