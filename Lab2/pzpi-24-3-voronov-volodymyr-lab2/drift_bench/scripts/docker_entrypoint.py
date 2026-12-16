"""Точка входу Docker-контейнера: ініціалізація БД, авто-підготовка адміна/seed і запуск Uvicorn."""

import os
import sys
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import OperationalError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from constants import RoleName
from database import SessionLocal, initialize_database
import models
from seed import seed_database
from utils.security import hash_password


def _wait_for_database(max_attempts: int = 20, delay_sec: float = 1.5) -> None:
    """Очікує готовності PostgreSQL перед ініціалізацією схеми."""
    for attempt in range(1, max_attempts + 1):
        try:
            initialize_database()
            return
        except OperationalError as exc:
            if attempt == max_attempts:
                raise
            print(
                f"[Entrypoint] Database not ready (attempt {attempt}/{max_attempts}): {exc}",
                flush=True,
            )
            time.sleep(delay_sec)


def _ensure_bootstrap_sys_admin() -> None:
    """Створює системного адміністратора зі змінних середовища, якщо його ще немає."""
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    full_name = os.getenv("BOOTSTRAP_ADMIN_NAME", "Системний Адміністратор").strip()
    if not email or len(password) < 8:
        return

    db = SessionLocal()
    try:
        role = db.scalars(
            select(models.Role).where(models.Role.name == RoleName.SYS_ADMIN.value)
        ).first()
        if role is None:
            role = models.Role(
                name=RoleName.SYS_ADMIN.value,
                description="Повне адміністрування інфраструктури та БД",
            )
            db.add(role)
            db.flush()

        existing = db.scalars(
            select(models.User).where(models.User.email == email)
        ).first()
        if existing is None:
            db.add(
                models.User(
                    role_id=role.id,
                    email=email,
                    password_hash=hash_password(password),
                    full_name=full_name,
                    is_active=True,
                )
            )
            db.commit()
            print(f"[Entrypoint] Ensured sys_admin account: {email}", flush=True)
        else:
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    _wait_for_database()
    _ensure_bootstrap_sys_admin()

    if os.getenv("AUTO_SEED", "false").strip().lower() in {"1", "true", "yes"}:
        seed_database()

    host = os.getenv("API_HOST", "0.0.0.0")
    port = os.getenv("API_PORT", "8000")
    os.execvp(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "main:app", "--host", host, "--port", port],
    )


if __name__ == "__main__":
    main()
