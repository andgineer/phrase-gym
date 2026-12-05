from pathlib import Path

from phrase_gym.deploy.service import Runner, Service, checked

UNIT = "phrase-gym-coach.service"
RESTART_SECONDS = 5


def specifiers_escaped(value: str) -> str:
    return value.replace("%", "%%")


def quoted(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{specifiers_escaped(escaped)}"'


def unit_content(service: Service) -> str:
    # ExecStart expands $NAME, so a literal dollar sign is doubled there but not in Environment.
    command = " ".join(quoted(argument).replace("$", "$$") for argument in service.program)
    environment = [
        f"Environment={quoted(f'{name}={value}')}" for name, value in service.environment.items()
    ]
    log = specifiers_escaped(str(service.log))
    return "\n".join(
        [
            "[Unit]",
            f"Description={service.description}",
            "",
            "[Service]",
            "Type=simple",
            f"ExecStart={command}",
            *environment,
            "Restart=always",
            f"RestartSec={RESTART_SECONDS}",
            f"StandardOutput=append:{log}",
            f"StandardError=append:{log}",
            "",
            "[Install]",
            "WantedBy=default.target",
            "",
        ],
    )


class UserUnit:
    def __init__(self, config_home: Path, run: Runner):
        self.path = config_home / "systemd" / "user" / UNIT
        self.run = run

    def systemctl(self, *arguments: str) -> None:
        checked(self.run(["systemctl", "--user", *arguments]))

    def install(self, service: Service) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(unit_content(service), encoding="utf-8")
        self.systemctl("daemon-reload")
        self.systemctl("enable", UNIT)
        # restart, unlike enable --now, also replaces a running process after a reinstall.
        self.systemctl("restart", UNIT)
        return self.path

    def uninstall(self) -> Path | None:
        if not self.path.exists():
            return None
        self.systemctl("disable", "--now", UNIT)
        self.path.unlink()
        self.systemctl("daemon-reload")
        self.run(["systemctl", "--user", "reset-failed", UNIT])
        return self.path
