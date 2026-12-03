from typing import Any

from sqlalchemy.orm import Session

from ..models.notification import Notification
from ..models.user import User
from ..schemas.notification import NotificationResponse
from ..utils.error_handler import ConversationNotFoundError, ValidationError


def create_notification(
    db: Session,
    user_id: str,
    type: str,
    title: str,
    body: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Notification:
    if type not in {"info", "success", "warning", "security", "document"}:
        type = "info"
    notification = Notification(
        user_id=user_id,
        type=type,
        title=title[:200],
        body=body,
        metadata_json=metadata,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def _to_response(notification: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=notification.id,
        type=notification.type,
        title=notification.title,
        body=notification.body,
        is_read=notification.is_read,
        metadata=notification.metadata_json,
        created_at=notification.created_at,
    )


def list_notifications(db: Session, user_id: str, limit: int = 50) -> list[NotificationResponse]:
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_to_response(row) for row in rows]


def unread_count(db: Session, user_id: str) -> int:
    return db.query(Notification).filter(Notification.user_id == user_id, Notification.is_read.is_(False)).count()


def mark_notification(db: Session, user: User, notification_id: str, is_read: bool) -> NotificationResponse:
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise ConversationNotFoundError("Notification not found")
    notification.is_read = is_read
    db.commit()
    db.refresh(notification)
    return _to_response(notification)


def delete_notification(db: Session, user: User, notification_id: str) -> None:
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise ConversationNotFoundError("Notification not found")
    db.delete(notification)
    db.commit()
