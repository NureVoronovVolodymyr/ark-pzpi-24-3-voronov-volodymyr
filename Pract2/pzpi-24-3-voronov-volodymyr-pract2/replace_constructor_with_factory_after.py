"""Приклад після рефакторингу: Replace Constructor with Factory Method (на основі User у Drift-Bench)."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import secrets

HASH_PREFIX = "pbkdf2_sha256$"
HASH_ITERATIONS = 100_000
MIN_PASSWORD_LENGTH = 8


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return f"{HASH_PREFIX}{HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    iterations = int(parts[1])
    salt = bytes.fromhex(parts[2])
    expected = bytes.fromhex(parts[3])
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


@dataclass(frozen=True)
class User:
    """Створення облікового запису йде через фабричні методи з чіткими інваріантами."""

    role_id: int
    email: str
    password_hash: str
    full_name: str
    preferred_locale: str
    preferred_units: str
    is_active: bool
    created_at: datetime

    @classmethod
    def create_with_password(
        cls,
        *,
        role_id: int,
        email: str,
        raw_password: str,
        full_name: str,
        preferred_locale: str = "uk",
        preferred_units: str = "SI",
        is_active: bool = True,
    ) -> "User":
        """Створює нового користувача, перевіряючи й хешуючи пароль автоматично."""
        if len(raw_password) < MIN_PASSWORD_LENGTH:
            raise ValueError("Пароль має містити щонайменше 8 символів")
        normalized_email = email.strip().lower()
        return cls(
            role_id=role_id,
            email=normalized_email,
            password_hash=hash_password(raw_password),
            full_name=full_name.strip(),
            preferred_locale=preferred_locale,
            preferred_units=preferred_units,
            is_active=is_active,
            created_at=datetime.now(timezone.utc),
        )

    @classmethod
    def from_backup(cls, record: dict) -> "User":
        """Відновлює користувача з резервної копії, перевіряючи формат збереженого хешу."""
        stored_hash = str(record["password_hash"])
        if not stored_hash.startswith(HASH_PREFIX):
            raise ValueError("Резервна копія має містити хеш PBKDF2-HMAC-SHA256")
        return cls(
            role_id=int(record["role_id"]),
            email=str(record["email"]).strip().lower(),
            password_hash=stored_hash,
            full_name=str(record["full_name"]).strip(),
            preferred_locale=str(record.get("preferred_locale", "uk")),
            preferred_units=str(record.get("preferred_units", "SI")),
            is_active=bool(record.get("is_active", True)),
            created_at=datetime.fromisoformat(record["created_at"]),
        )
