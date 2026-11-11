from pathlib import Path
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/manage.py [seed | run | test | db-up | db-down]")
        sys.exit(1)

    command = sys.argv[1]
    commands = {
        "seed": [sys.executable, "seed.py"],
        "run": [sys.executable, "-m", "uvicorn", "main:app", "--reload"],
        "test": [sys.executable, "-m", "pytest", "-v"],
        "db-up": ["docker", "compose", "up", "-d"],
        "db-down": ["docker", "compose", "down"],
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        sys.exit(1)

    try:
        sys.exit(subprocess.call(commands[command], cwd=PROJECT_ROOT))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()