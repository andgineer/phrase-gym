import ast
import subprocess
import sys
from pathlib import Path

import pytest

import phrase_gym

PACKAGE = Path(phrase_gym.__file__).parent
SERVER_STACK = ("fastapi", "starlette", "uvicorn", "fsrs", "phrase_gym.server")
FORBIDDEN = {
    "server": ("phrase_gym.coach",),
    "coach": SERVER_STACK,
    "contracts": (*SERVER_STACK, "phrase_gym.coach"),
    "deploy": SERVER_STACK,
}


def imported_modules(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def within(name: str, prefixes: tuple[str, ...]) -> bool:
    return any(name == prefix or name.startswith(f"{prefix}.") for prefix in prefixes)


@pytest.mark.parametrize("area", sorted(FORBIDDEN))
def test_source_imports_respect_the_package_boundary(area):
    violations = [
        f"{path.relative_to(PACKAGE)} imports {name}"
        for path in sorted((PACKAGE / area).rglob("*.py"))
        for name in sorted(imported_modules(path))
        if within(name, FORBIDDEN[area])
    ]
    assert not violations


def loaded_modules(*modules: str) -> set[str]:
    script = "\n".join(
        [
            "import importlib, sys",
            *(f"importlib.import_module({module!r})" for module in modules),
            "print('\\n'.join(sys.modules))",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    return set(result.stdout.split())


def test_server_command_and_app_load_no_coach_code():
    loaded = loaded_modules("phrase_gym.server.main", "phrase_gym.server.app")
    assert "fastapi" in loaded
    assert not [name for name in loaded if within(name, ("phrase_gym.coach",))]


def test_coach_command_loads_no_server_stack():
    loaded = loaded_modules("phrase_gym.coach.main")
    assert "phrase_gym.coach.worker" in loaded
    assert not [name for name in loaded if within(name, SERVER_STACK)]
    assert not [name for name in loaded if within(name, ("mlx", "mlx_audio"))]


def test_coach_service_registration_loads_no_server_stack():
    loaded = loaded_modules("phrase_gym.deploy.coach_service")
    assert "phrase_gym.deploy.launchd" in loaded
    assert "phrase_gym.deploy.systemd" in loaded
    assert not [name for name in loaded if within(name, SERVER_STACK)]
