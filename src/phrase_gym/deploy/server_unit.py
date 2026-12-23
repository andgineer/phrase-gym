from dataclasses import dataclass

SERVICE_NAME = "phrase-gym"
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

    @property
    def root(self) -> str:
        return f"{self.home}/phrase-gym"

    @property
    def data(self) -> str:
        return f"{self.root}/data"

    @property
    def releases(self) -> str:
        return f"{self.root}/releases"

    @property
    def release(self) -> str:
        return f"{self.releases}/{self.version}"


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
