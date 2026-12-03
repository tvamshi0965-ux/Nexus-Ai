from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import settings
from ..models.conversation import Conversation
from ..models.document import Document
from ..models.document_chunk import DocumentChunk
from ..models.message import Message
from ..models.notification import Notification
from ..models.user import User
from ..models.user_settings import UserSettings
from ..schemas.user import UserResponse, UserUpdateRequest
from ..services import vector_service
from ..utils.error_handler import AppError, ValidationError
from ..utils.security import hash_password, verify_password


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        profile_image=user.profile_image,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email.lower()).first()


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def create_user(db: Session, full_name: str, email: str, password_hash: str) -> User:
    if get_user_by_email(db, email):
        raise ValidationError("Email is already registered")
    user = User(full_name=full_name.strip(), email=email.lower(), password_hash=password_hash)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: User, payload: UserUpdateRequest) -> User:
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "full_name" and value is not None:
            value = value.strip()
            if not value:
                raise ValidationError("Full name cannot be empty")
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AppError("Current password is incorrect", status_code=401)
    if current_password == new_password:
        raise ValidationError("New password must be different")
    user.password_hash = hash_password(new_password)
    user.token_version = (user.token_version or 0) + 1
    user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise AppError("Password is incorrect", status_code=401)

    conversation_ids = [row.id for row in db.query(Conversation.id).filter(Conversation.user_id == user.id).all()]
    document_ids = [row.id for row in db.query(Document.id).filter(Document.user_id == user.id).all()]

    if document_ids:
        chunk_ids = [row.id for row in db.query(DocumentChunk.id).filter(DocumentChunk.document_id.in_(document_ids)).all()]
        vector_service.delete_chunks(chunk_ids)
        db.query(DocumentChunk).filter(DocumentChunk.document_id.in_(document_ids)).delete(synchronize_session=False)
        db.query(Document).filter(Document.id.in_(document_ids)).delete(synchronize_session=False)

    if conversation_ids:
        db.query(Message).filter(Message.conversation_id.in_(conversation_ids)).delete(synchronize_session=False)
        db.query(Conversation).filter(Conversation.id.in_(conversation_ids)).delete(synchronize_session=False)

    db.query(Notification).filter(Notification.user_id == user.id).delete(synchronize_session=False)
    db.query(UserSettings).filter(UserSettings.user_id == user.id).delete(synchronize_session=False)

    avatar_path = getattr(user, "profile_image", None)
    if avatar_path and avatar_path.startswith("/api/users/avatars/"):
        filename = avatar_path.rsplit("/", 1)[-1]
        try:
            Path(settings.upload_dir).joinpath("avatars", filename).unlink(missing_ok=True)
        except OSError:
            pass

    db.delete(user)
    db.commit()
