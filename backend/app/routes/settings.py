from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import User
from ..schemas.settings import SettingsResponse, SettingsUpdateRequest
from ..services import settings_service
from ..utils.dependencies import get_current_user

router = APIRouter(prefix="/api/users/me/settings", tags=["settings"])


@router.get("", response_model=SettingsResponse)
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> SettingsResponse:
    return settings_service.get_settings(db, user)


@router.patch("", response_model=SettingsResponse)
def update_settings(
    payload: SettingsUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SettingsResponse:
    return settings_service.update_settings(db, user, payload)
