"""Password hashing and signed tokens."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.exceptions import UnauthorizedError

ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Verified when an email is unknown, so both login failures take similar time.
DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def create_token(secret: str, token_type: str, lifetime: timedelta, **claims: Any) -> str:
    now = datetime.now(UTC)
    payload = {**claims, "typ": token_type, "iat": now, "exp": now + lifetime}
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_token(secret: str, token: str, token_type: str) -> dict[str, Any]:
    """Return the claims of a valid token of the expected type."""
    try:
        claims = jwt.decode(
            token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "typ"]}
        )
        if claims["typ"] != token_type:
            raise UnauthorizedError("Invalid or expired token.")
        claims["sub"] = uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise UnauthorizedError("Invalid or expired token.") from exc
    return claims
