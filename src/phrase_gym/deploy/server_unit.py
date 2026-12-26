import re
from dataclasses import dataclass

SERVICE_NAME = "phrase-gym"
UNIT_PATH = f"/etc/systemd/system/{SERVICE_NAME}.service"
DEFAULT_FOLDER = "phrase-gym"
DATABASE_NAME = "phrase-gym.sqlite3"

# network-online.target does not wait for tailscaled, which matters after a reboot.
TAILSCALE_WAIT = (
    "/bin/sh -c 'for i in $(seq 1 30); do tailscale ip -4 >/dev/null 2>&1 "
    "&& exit 0; sleep 1; done; exit 1'"
)


@dataclass(frozen=True)
class ServerInstall:
    user: str
    home: str
    version: str
    port: int
    origin: str
    folder: str = DEFAULT_FOLDER

    @property
    def root(self) -> str:
        return f"{self.home}/{self.folder}"

    @property
    def data(self) -> str:
        return f"{self.root}/data"

    @property
    def releases(self) -> str:
        return f"{self.root}/releases"

    @property
    def release(self) -> str:
        return f"{self.releases}/{self.version}"


USER_LINE = re.compile(r"^User=(\S+)$", re.MULTILINE)
START_LINE = re.compile(
    r"^ExecStart=(?P<home>/\S+)/(?P<folder>[^/\s]+)/releases/(?P<version>[^/\s]+)"
    r"/bin/phrase-gym run --port (?P<port>\d+) --data-dir (?P<data>\S+) "
    r"--tailscale-origin (?P<origin>\S+)$",
    re.MULTILINE,
)


def parse_unit(unit: str) -> ServerInstall | None:
    user, start = USER_LINE.search(unit), START_LINE.search(unit)
    if not user or not start:
        return None
    install = ServerInstall(
        user[1],
        start["home"],
        start["version"],
        int(start["port"]),
        start["origin"],
        start["folder"],
    )
    return install if install.data == start["data"] else None


def server_unit(install: ServerInstall) -> str:
    # ProtectHome=tmpfs hides the neighbouring app's data, which the same user owns.
    return f"""\
[Unit]
Description=Phrase Gym
After=network-online.target tailscaled.service
Wants=network-online.target tailscaled.service

[Service]
Type=simple
User={install.user}
WorkingDirectory={install.data}
ExecStartPre={TAILSCALE_WAIT}
ExecStart={install.release}/bin/phrase-gym run --port {install.port} \
--data-dir {install.data} --tailscale-origin {install.origin}
Restart=always
RestartSec=5
MemoryHigh=250M
MemoryMax=300M
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=tmpfs
BindReadOnlyPaths={install.root}
BindPaths={install.data}
PrivateTmp=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectKernelLogs=true
ProtectControlGroups=true
RestrictSUIDSGID=true
RestrictRealtime=true
RestrictNamespaces=true
LockPersonality=true
MemoryDenyWriteExecute=true
SystemCallArchitectures=native
CapabilityBoundingSet=
AmbientCapabilities=

[Install]
WantedBy=multi-user.target
"""
