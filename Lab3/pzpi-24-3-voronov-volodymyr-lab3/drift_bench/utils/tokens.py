"""Short-lived signed access tokens for the REST API."""

import os
from datetime import datetime, timedelta, timezone

import jwt

ACCESS_TOKEN_LIFETIME_SECONDS = 30 * 60
MIN_SIGNING_KEY_LENGTH = 32


class TokenConfigurationError(RuntimeError):
    """Raised when access-token signing is not configured securely."""


def _signing_key() -> str:
    key = os.getenv("JWT_SECRET_KEY")
    if key is None or len(key) < MIN_SIGNING_KEY_LENGTH:
        raise TokenConfigurationError(
            "JWT_SECRET_KEY must contain at least 32 characters"
        )
    return key


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TOKEN_LIFETIME_SECONDS),
        },
        _signing_key(),
        algorithm="HS256",
    )


def decode_access_token(token: str) -> int:
    payload = jwt.decode(token, _signing_key(), algorithms=["HS256"])
    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise jwt.InvalidTokenError("Token subject is invalid")
    try:
        return int(subject)
    except ValueError as exc:
        raise jwt.InvalidTokenError("Token subject is invalid") from exc
