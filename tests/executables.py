"""Fake command-line programs that run Python source on every platform the tests run on."""

import io
import platform
import sys
import zipfile
from importlib.resources import files
from pathlib import Path


def python_program(path: Path, source: str) -> Path:
    """An executable at *path* running *source*; on Windows a native ``.exe`` like installed CLIs.

    Inside the program, ``sys.argv[0]`` names it; ``__file__`` does not on Windows.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        path.write_text(f"#!{sys.executable}\n{source}", encoding="utf-8")
        path.chmod(0o755)
        return path
    # pip's console-script launcher: the .exe runs the shebang's Python on the zip appended to it.
    launcher = "t64-arm.exe" if platform.machine().upper() == "ARM64" else "t64.exe"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("__main__.py", source)
    program = path if path.suffix.lower() == ".exe" else path.with_name(f"{path.name}.exe")
    program.write_bytes(
        (files("distlib") / launcher).read_bytes()
        + f'#!"{sys.executable}"\r\n'.encode()
        + archive.getvalue()
    )
    return program
