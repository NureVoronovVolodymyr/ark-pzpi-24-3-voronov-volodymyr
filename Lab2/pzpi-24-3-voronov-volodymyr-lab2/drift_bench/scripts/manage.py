"""Скрипт керування локальним запуском, наповненням БД та тестуванням Drift-Bench."""

import os
from pathlib import Path
import subprocess
import sys


def _resolve_project_root() -> Path:
    """Визначає корінь проєкту незалежно від того, чи лежить скрипт у корені, чи в scripts/."""
    script_dir = Path(__file__).resolve().parent
    if (script_dir / "main.py").exists():
        return script_dir
    if (script_dir.parent / "main.py").exists():
        return script_dir.parent
    return script_dir


def _resolve_python_executable(project_root: Path) -> str:
    """Повертає поточний активований venv або шукає локальний .venv/venv у проєкті."""
    if sys.prefix != sys.base_prefix:
        return sys.executable

    candidates = [
        project_root / ".venv" / "Scripts" / "python.exe",
        project_root / ".venv" / "bin" / "python",
        project_root / "venv" / "Scripts" / "python.exe",
        project_root / "venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return sys.executable


def _build_env(project_root: Path, command: str) -> dict[str, str]:
    """Налаштовує PYTHONPATH та ізолює тестовий запуск від зовнішнього PostgreSQL."""
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{project_root}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else str(project_root)
    )
    if command == "test":
        # Запобігає спробі FastAPI lifespan підключитися до вимкненого PostgreSQL під час тестів
        env["DATABASE_URL"] = "sqlite:///:memory:"
    return env


def main() -> None:
    if len(sys.argv) < 2:
        print(
            "Usage: python manage.py "
            "[seed | bootstrap-admin | run | test | db-up | db-down]"
        )
        sys.exit(1)

    project_root = _resolve_project_root()
    python_exe = _resolve_python_executable(project_root)
    command = sys.argv[1]
    extra_args = sys.argv[2:]

    commands = {
        "seed": [python_exe, "seed.py", *extra_args],
        "bootstrap-admin": [python_exe, "scripts/bootstrap_admin.py", *extra_args],
        "run": [python_exe, "-m", "uvicorn", "main:app", "--reload", *extra_args],
        "test": [python_exe, "-m", "pytest", "-v", *extra_args],
        "db-up": ["docker", "compose", "up", "-d", *extra_args],
        "db-down": ["docker", "compose", "down", *extra_args],
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        sys.exit(1)

    env = _build_env(project_root, command)
    try:
        exit_code = subprocess.call(commands[command], cwd=project_root, env=env)
        sys.exit(exit_code)
    except FileNotFoundError as exc:
        print(f"Command executable not found: {exc.filename}")
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()