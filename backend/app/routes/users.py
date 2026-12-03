import time
from pathlib import Path

from fastapi import APIRouter, Depends, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import get_db
from ..models.user import User
from ..schemas.auth import TokenResponse
from ..schemas.user import DeleteAccountRequest, PasswordChangeRequest, UserResponse, UserUpdateRequest
from ..services import notification_service, user_service
from ..utils.dependencies import get_current_user
from ..utils.error_handler import ConversationNotFoundError, ValidationError
from ..utils.file_validation import validate_avatar_upload
from ..utils.rate_limit import limiter
from ..utils.security import create_access_token, create_refresh_token

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(user: User = Depends(get_current_user)) -> UserResponse:
    return user_service.to_user_response(user)


@router.patch("/me", response_model=UserResponse)
def update_current_user_profile(
    payload: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated = user_service.update_user(db, user, payload)
    notification_service.create_notification(db, user.id, "success", "Profile updated", "Your profile information was updated.")
    return user_service.to_user_response(updated)


@router.post("/me/avatar", response_model=UserResponse)
@limiter.limit(settings.upload_rate_limit)
async def upload_avatar(
    request: Request,
    file: UploadFile,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    error = validate_avatar_upload(file)
    if error:
        raise ValidationError(error)

    content = await file.read()
    ext = "." + (file.filename or "avatar.png").rsplit(".", 1)[-1].lower()
    filename = f"{user.id}_{int(time.time())}{ext}"
    avatar_dir = Path(settings.upload_dir) / "avatars"
    avatar_dir.mkdir(parents=True, exist_ok=True)
    (avatar_dir / filename).write_bytes(content)

    user.profile_image = f"/api/users/avatars/{filename}"
    db.commit()
    db.refresh(user)
    notification_service.create_notification(db, user.id, "success", "Profile photo updated", "Your avatar was updated.")
    return user_service.to_user_response(user)


@router.get("/avatars/{filename}")
def get_avatar(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise ConversationNotFoundError("Avatar not found")
    path = Path(settings.upload_dir) / "avatars" / filename
    if not path.exists():
        raise ConversationNotFoundError("Avatar not found")
    return FileResponse(path)


@router.patch("/me/password", response_model=TokenResponse)
@limiter.limit(settings.auth_rate_limit)
def change_password(
    request: Request,
    payload: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TokenResponse:
    updated = user_service.change_password(db, user, payload.current_password, payload.new_password)
    notification_service.create_notification(db, user.id, "security", "Password changed", "Your account password was changed.")
    return TokenResponse(
        access_token=create_access_token(updated),
        refresh_token=create_refresh_token(updated),
        user=user_service.to_user_response(updated),
    )


@router.delete("/me")
@limiter.limit(settings.auth_rate_limit)
def delete_account(
    request: Request,
    payload: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    user_service.delete_user(db, user, payload.password)
    return {"status": "deleted"}
