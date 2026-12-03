from datetime import datetime, timedelta

import bcrypt
import jwt

from ..config import settings
from ..models.user import User


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _create_token(user: User, token_type: str, expires_minutes: int) -> str:
    if not settings.jwt_secret:
        raise ValueError("JWT secret is not configured")
    now = datetime.utcnow()
    payload = {
        "sub": user.id,
        "email": user.email,
        "type": token_type,
        "tv": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user: User) -> str:
    return _create_token(user, "access", settings.jwt_access_expire_minutes)


def create_refresh_token(user: User) -> str:
    return _create_token(user, "refresh", settings.jwt_refresh_expire_minutes)


def decode_token(token: str, expected_type: str) -> dict:
    if not settings.jwt_secret:
        raise ValueError("JWT secret is not configured")
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise ValueError("Invalid token type")
    return payload
