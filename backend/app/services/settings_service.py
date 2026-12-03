from datetime import datetime

from sqlalchemy.orm import Session

from ..models.user import User
from ..models.user_settings import UserSettings
from ..schemas.settings import SettingsResponse, SettingsUpdateRequest

DEFAULT_SETTINGS = {
    "theme": "dark",
    "fontSize": "medium",
    "animations": "full",
    "reducedMotion": False,
    "sendOnEnter": True,
    "autoScroll": True,
    "showTimestamps": True,
    "compactMode": False,
    "responseStyle": "balanced",
    "responseLength": "balanced",
    "tone": "friendly",
    "language": "en",
    "systemInstructions": "",
    "contextLimit": 30,
    "documentChatEnabled": True,
}


def _get_or_create(db: Session, user: User) -> UserSettings:
    row = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    if row:
        return row
    row = UserSettings(user_id=user.id, data=dict(DEFAULT_SETTINGS))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _merged(row: UserSettings) -> dict:
    return {**DEFAULT_SETTINGS, **(row.data or {})}


def get_settings(db: Session, user: User) -> SettingsResponse:
    row = _get_or_create(db, user)
    return SettingsResponse(data=_merged(row), updated_at=row.updated_at)


def update_settings(db: Session, user: User, payload: SettingsUpdateRequest) -> SettingsResponse:
    row = _get_or_create(db, user)
    row.data = {**(row.data or {}), **(payload.data or {})}
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return SettingsResponse(data=_merged(row), updated_at=row.updated_at)
