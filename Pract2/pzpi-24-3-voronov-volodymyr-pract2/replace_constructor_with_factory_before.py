"""Приклад до рефакторингу: Replace Constructor with Factory Method (на основі User у Drift-Bench)."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import secrets

HASH_ITERATIONS = 100_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return f"pbkdf2_sha256${HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


@dataclass
class User:
    """Антипатерн: кожен клієнтський виклик має вручну хешувати пароль і знати формат."""

    role_id: int
    email: str
    password_hash: str
    full_name: str
    preferred_locale: str = "uk"
    preferred_units: str = "SI"
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def register_user(role_id: int, email: str, password: str, full_name: str) -> User:
    return User(
        role_id=role_id,
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
    )


def restore_user_from_backup(record: dict) -> User:
    return User(
        role_id=record["role_id"],
        email=record["email"],
        password_hash=record["password_hash"],
        full_name=record["full_name"],
        preferred_locale=record["preferred_locale"],
        preferred_units=record["preferred_units"],
        is_active=record["is_active"],
        created_at=datetime.fromisoformat(record["created_at"]),
    )
