import platform
import sys

PYTHON_VERSION = (3, 13)
MIN_MACOS_MAJOR = 14


def supports_native_speech() -> bool:
    macos_major = platform.mac_ver()[0].partition(".")[0]
    return (
        sys.platform == "darwin"
        and platform.machine() == "arm64"
        and sys.version_info[:2] == PYTHON_VERSION
        and macos_major.isdecimal()
        and int(macos_major) >= MIN_MACOS_MAJOR
    )
