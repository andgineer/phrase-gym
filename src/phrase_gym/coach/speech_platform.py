import platform
import sys
import sysconfig

PYTHON_VERSION = (3, 13)
MIN_MACOS_MAJOR = 14
MIN_GLIBC = (2, 28)


def supports_native_speech() -> bool:
    macos_major = platform.mac_ver()[0].partition(".")[0]
    return (
        sys.platform == "darwin"
        and platform.machine() == "arm64"
        and sys.version_info[:2] == PYTHON_VERSION
        and macos_major.isdecimal()
        and int(macos_major) >= MIN_MACOS_MAJOR
    )


def _glibc() -> tuple[int, ...]:
    library, version = platform.libc_ver()
    return tuple(map(int, version.split(".")[:2])) if library == "glibc" else ()


def styletts_build() -> str | None:
    """The pinned StyleTTS2 build this Python can run, or None."""
    if supports_native_speech():
        return "macos-arm64"
    if sys.version_info[:2] != PYTHON_VERSION:
        return None
    # The interpreter's own architecture decides: an emulated Python needs emulated wheels.
    interpreter = sysconfig.get_platform()
    if interpreter == "win-amd64":
        return "windows-x86_64"
    if interpreter in ("linux-x86_64", "linux-aarch64") and _glibc() >= MIN_GLIBC:
        return interpreter
    return None
