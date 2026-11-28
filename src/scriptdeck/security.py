"""Password hashing and access tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from .config import settings

_password_hasher = PasswordHash.recommended()
# Checked when the email doesn't exist, so a failed login always takes the same time.
DUMMY_HASH = _password_hasher.hash("dummy password")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Return the Argon2id hash of a plaintext password."""
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a plaintext password against its stored hash."""
    return _password_hasher.verify(password, hashed_password)


def create_access_token(user_id: int) -> str:
    """Return a signed JWT that identifies the user until it expires."""
    expire = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)

    payload = {"sub": str(user_id), "exp": expire}

    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """Return the user id from a valid token; raise InvalidTokenError otherwise."""
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        options={"require": ["exp", "sub"]},
    )
    return int(payload["sub"])
