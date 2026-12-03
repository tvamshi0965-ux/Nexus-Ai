from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import User
from ..schemas.notification import NotificationResponse, NotificationUpdateRequest
from ..services import notification_service
from ..utils.dependencies import get_current_user

router = APIRouter(prefix="/api/users/me/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationResponse])
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[NotificationResponse]:
    return notification_service.list_notifications(db, user.id)


@router.patch("/{notification_id}", response_model=NotificationResponse)
def update_notification(
    notification_id: str,
    payload: NotificationUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    is_read = payload.is_read if payload.is_read is not None else True
    return notification_service.mark_notification(db, user, notification_id, is_read)


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    notification_service.delete_notification(db, user, notification_id)
    return {"status": "deleted", "id": notification_id}
