"""The learner's cloud disk as a local folder, behind fake rclone and zstd programs."""

import time
from types import SimpleNamespace
from unittest.mock import patch

from phrase_gym.deploy import backup_job
from tests.executables import python_program

SOURCE = "yandex:Backup/phrase-gym-20261227-153503"

RCLONE = """
import os, shutil, sys
from pathlib import Path
disk, log = Path({disk!r}), Path({log!r})
command, *words = sys.argv[1:]
with log.open("a", encoding="utf-8") as lines:
    lines.write(" ".join([command, *words]) + "\\n")
if os.environ.get("RCLONE_IS_NOT_CONFIGURED"):
    sys.exit("didn't find section in config file")
listing, places = None, []
while words:
    word = words.pop(0)
    if word == "--files-from":
        listing = Path(words.pop(0))
    elif word in ("--stats", "--stats-log-level"):
        words.pop(0)
    elif not word.startswith("--"):
        places.append(disk / word.partition(":")[2] if word.startswith("yandex:") else Path(word))
if command == "mkdir":
    places[0].mkdir(parents=True, exist_ok=True)
elif command == "lsf":
    if not places[0].is_dir():
        sys.exit("directory not found")
    print("".join(f"{{path.name}}\\n" for path in places[0].iterdir() if path.is_file()), end="")
elif command == "copy":
    for name in listing.read_text(encoding="utf-8").splitlines():
        if (places[0] / name).is_file():
            (places[1] / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(places[0] / name, places[1] / name)
elif command == "copyto":
    shutil.copy(*places)
elif command == "moveto":
    places[0].replace(places[1])
elif command == "deletefile":
    places[0].unlink()
"""

ZSTD = """
import sys, zlib
from pathlib import Path
source, target = Path(sys.argv[3]), Path(sys.argv[5])
content = source.read_bytes()
try:
    target.write_bytes(zlib.decompress(content) if sys.argv[2] == "-d" else zlib.compress(content))
except zlib.error:
    sys.exit(f"{source}: unsupported format")
"""


class CloudDisk:
    def __init__(self, tmp_path, programs):
        self.root, self.log = tmp_path / "disk", tmp_path / "rclone.log"
        self.root.mkdir()
        self.log.touch()
        fake = RCLONE.format(disk=str(self.root), log=str(self.log))
        self.programs = [
            python_program(programs / "rclone", fake),
            python_program(programs / "zstd", ZSTD),
        ]

    def folder(self, remote=SOURCE):
        return self.root / remote.partition(":")[2]

    def back_up(self, data, stamp, remote=SOURCE):
        """Runs the real nightly job as if at that time."""
        self.folder(remote).mkdir(parents=True, exist_ok=True)
        then = time.strptime(stamp, "%Y-%m-%dT%H%M")
        clock = SimpleNamespace(gmtime=lambda: then, strftime=time.strftime)
        with patch.object(backup_job, "time", clock):
            backup_job.back_up(data, remote)

    def snapshots(self, remote=SOURCE):
        return sorted(self.folder(remote).glob("phrase-gym-*.sqlite3.zst"))

    def commands(self):
        return [line.split() for line in self.log.read_text(encoding="utf-8").splitlines()]
