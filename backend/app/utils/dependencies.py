from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import get_db
from ..models.user import User
from ..utils import security

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not settings.jwt_secret:
        raise HTTPException(status_code=500, detail="JWT authentication is not configured")
    try:
        payload = security.decode_token(credentials.credentials, "access")
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc

    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive or not found")
    if payload.get("tv") != user.token_version:
        raise HTTPException(status_code=401, detail="Session has been invalidated")
    return user


def get_current_user_id(user: User = Depends(get_current_user)) -> str:
    return user.id
