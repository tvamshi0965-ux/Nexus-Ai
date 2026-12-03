from datetime import datetime

from sqlalchemy.orm import Session

from ..models.conversation import Conversation
from ..models.message import Message
from ..utils.error_handler import ConversationNotFoundError, UnauthorizedConversationError, ValidationError


def create_conversation(db: Session, user_id: str, title: str = "New conversation") -> Conversation:
    conversation = Conversation(user_id=user_id, title=title or "New conversation")
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def get_conversation(db: Session, conversation_id: str, user_id: str | None = None) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation:
        raise ConversationNotFoundError("Conversation not found")
    if user_id is not None and conversation.user_id != user_id:
        raise UnauthorizedConversationError()
    return conversation


def list_conversations(db: Session, user_id: str) -> list[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )


def get_messages(db: Session, conversation_id: str) -> list[Message]:
    return (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at, Message.id)
        .all()
    )


def add_message(
    db: Session,
    conversation_id: str,
    role: str,
    content: str,
    status: str = "completed",
) -> Message:
    if role not in {"user", "assistant"}:
        raise ValidationError("Invalid message role")
    if status not in {"completed", "failed", "interrupted"}:
        raise ValidationError("Invalid message status")
    message = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        status=status,
    )
    db.add(message)
    return message


def touch_conversation(db: Session, conversation: Conversation) -> None:
    conversation.updated_at = datetime.utcnow()


def rename_conversation(db: Session, conversation_id: str, user_id: str, title: str) -> Conversation:
    clean_title = " ".join(title.split())[:255]
    if not clean_title:
        raise ValidationError("Title cannot be empty")
    conversation = get_conversation(db, conversation_id, user_id)
    conversation.title = clean_title
    touch_conversation(db, conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def delete_conversation(db: Session, conversation_id: str, user_id: str) -> None:
    conversation = get_conversation(db, conversation_id, user_id)
    db.query(Message).filter(Message.conversation_id == conversation.id).delete()
    db.delete(conversation)
    db.commit()
