from sqlalchemy.orm import Session

from ..models.user import User
from ..schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from ..services import user_service
from ..utils import security
from fastapi import HTTPException


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=security.create_access_token(user),
        refresh_token=security.create_refresh_token(user),
        user=user_service.to_user_response(user),
    )


def register(db: Session, payload: RegisterRequest) -> TokenResponse:
    password_hash = security.hash_password(payload.password)
    user = user_service.create_user(db, payload.full_name, payload.email, password_hash)
    return _token_response(user)


def login(db: Session, payload: LoginRequest) -> TokenResponse:
    user = user_service.get_user_by_email(db, payload.email)
    if not user or not user.is_active or not security.verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return _token_response(user)


def logout(db: Session, user: User) -> None:
    user.token_version += 1
    db.commit()


def refresh(db: Session, payload: RefreshRequest) -> TokenResponse:
    try:
        token_payload = security.decode_token(payload.refresh_token, "refresh")
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from exc

    user = db.get(User, token_payload.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive or not found")
    if token_payload.get("tv") != user.token_version:
        raise HTTPException(status_code=401, detail="Session has been invalidated")
    return _token_response(user)
