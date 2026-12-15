from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings
from app.core.errors import AppError

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "papermind"
JWT_AUDIENCE = "papermind-api"
MAX_SQLITE_ID = 2**63 - 1

_password_hasher = PasswordHash.recommended()
_dummy_hash = _password_hasher.hash("PaperMind dummy authentication password")


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    verified = _password_hasher.verify(password, stored_hash or _dummy_hash)
    return stored_hash is not None and verified


def invalid_credentials() -> AppError:
    return AppError(
        401,
        "invalid_credentials",
        "Invalid email, password or bearer token.",
        {"WWW-Authenticate": "Bearer"},
    )


def signing_key(settings: Settings) -> str:
    if settings.jwt_secret is None:
        raise AppError(503, "auth_not_configured", "Token authentication is unavailable.")
    return settings.jwt_secret.get_secret_value()


def issue_token(user_id: int, settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.jwt_access_minutes),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        },
        signing_key(settings),
        algorithm=JWT_ALGORITHM,
    )


def read_token(token: str, settings: Settings) -> int:
    key = signing_key(settings)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise invalid_credentials() from None
    subject = claims["sub"]
    if not isinstance(subject, str) or not (
        1 <= len(subject) <= 19 and subject.isascii() and subject.isdecimal()
    ):
        raise invalid_credentials()
    user_id = int(subject)
    if not 1 <= user_id <= MAX_SQLITE_ID:
        raise invalid_credentials()
    return user_id
