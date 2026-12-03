from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import get_db
from ..models.user import User
from ..schemas.auth import LoginRequest, LogoutResponse, RefreshRequest, RegisterRequest, TokenResponse
from ..schemas.user import UserResponse, UserUpdateRequest
from ..services import auth_service, user_service
from ..utils.dependencies import get_current_user
from ..utils.rate_limit import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse)
@limiter.limit(settings.auth_rate_limit)
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return auth_service.register(db, payload)


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.auth_rate_limit)
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return auth_service.login(db, payload)


@router.post("/logout", response_model=LogoutResponse)
def logout(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> LogoutResponse:
    auth_service.logout(db, user)
    return LogoutResponse()


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user)) -> UserResponse:
    return user_service.to_user_response(user)


@router.patch("/me", response_model=UserResponse)
def update_me(payload: UserUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    updated = user_service.update_user(db, user, payload)
    return user_service.to_user_response(updated)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return auth_service.refresh(db, payload)
