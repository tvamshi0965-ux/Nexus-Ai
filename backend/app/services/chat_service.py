from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..models.conversation import Conversation
from ..models.message import Message
from ..repositories import chat_repository as repo
from ..schemas.chat import ChatRequest, ChatResponse
from ..schemas.conversation import ConversationResponse, DeleteResponse, NewConversationResponse, RenameConversationRequest
from ..schemas.message import HistoryResponse, MessageResponse
from ..services.ai_service import ai_service
from ..utils.error_handler import AIServiceError, ValidationError


@dataclass
class PreparedChat:
    conversation_id: str
    user_message_id: str | None
    history: list[Message]
    last_assistant_id: str | None


def title_for_message(message: str) -> str:
    clean = " ".join(message.split())
    return clean[:60] if clean else "New conversation"


def to_message_response(message: Message) -> MessageResponse:
    return MessageResponse(
        id=message.id,
        role=message.role,
        content=message.content,
        status=message.status,
        created_at=message.created_at,
    )


def to_conversation_response(conversation: Conversation) -> ConversationResponse:
    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=len(conversation.messages),
    )


def create_conversation(db: Session, user_id: str) -> NewConversationResponse:
    conversation = repo.create_conversation(db, user_id, "New conversation")
    return NewConversationResponse(conversation_id=conversation.id, title=conversation.title)


def list_conversations(db: Session, user_id: str) -> list[ConversationResponse]:
    return [to_conversation_response(conversation) for conversation in repo.list_conversations(db, user_id)]


def get_history(db: Session, conversation_id: str, user_id: str) -> HistoryResponse:
    conversation = repo.get_conversation(db, conversation_id, user_id)
    messages = repo.get_messages(db, conversation.id)
    return HistoryResponse(
        conversation_id=conversation.id,
        messages=[to_message_response(message) for message in messages],
    )


def rename_conversation(db: Session, conversation_id: str, user_id: str, payload: RenameConversationRequest) -> ConversationResponse:
    conversation = repo.rename_conversation(db, conversation_id, user_id, payload.title)
    return to_conversation_response(conversation)


def delete_conversation(db: Session, conversation_id: str, user_id: str) -> DeleteResponse:
    repo.delete_conversation(db, conversation_id, user_id)
    return DeleteResponse()


def prepare_chat(db: Session, user_id: str, payload: ChatRequest) -> PreparedChat:
    clean_message = payload.message.strip()
    if not clean_message:
        raise ValidationError("Message cannot be empty")

    if payload.conversation_id:
        conversation = repo.get_conversation(db, payload.conversation_id, user_id)
    else:
        conversation = repo.create_conversation(db, user_id, title_for_message(clean_message))

    user_message_id = None
    last_assistant_id = None

    if payload.regenerate:
        messages = repo.get_messages(db, conversation.id)
        if not messages or messages[-1].role != "assistant":
            raise ValidationError("No assistant response is available to regenerate")
        last_assistant_id = messages[-1].id
        history = messages[:-1]
    else:
        user_message = repo.add_message(db, conversation.id, "user", clean_message, "completed")
        db.commit()
        db.refresh(user_message)
        user_message_id = user_message.id
        history = repo.get_messages(db, conversation.id)

    return PreparedChat(
        conversation_id=conversation.id,
        user_message_id=user_message_id,
        history=history,
        last_assistant_id=last_assistant_id,
    )


def complete_chat(
    db: Session,
    user_id: str,
    conversation_id: str,
    content: str,
    last_assistant_id: str | None = None,
) -> Message:
    conversation = repo.get_conversation(db, conversation_id, user_id)

    if last_assistant_id:
        existing = db.get(Message, last_assistant_id)
        if existing and existing.conversation_id == conversation.id:
            db.delete(existing)

    assistant_message = repo.add_message(db, conversation.id, "assistant", content, "completed")
    repo.touch_conversation(db, conversation)
    db.commit()
    db.refresh(assistant_message)
    return assistant_message


def send_message(db: Session, user_id: str, payload: ChatRequest) -> ChatResponse:
    prepared = prepare_chat(db, user_id, payload)

    try:
        content = ai_service.generate_response(prepared.history, response_style=payload.response_style)
    except AIServiceError as exc:
        raise exc

    assistant_message = complete_chat(
        db,
        user_id,
        prepared.conversation_id,
        content,
        prepared.last_assistant_id,
    )

    return ChatResponse(
        conversation_id=prepared.conversation_id,
        message=assistant_message.content,
        assistant_message_id=assistant_message.id,
        user_message_id=prepared.user_message_id,
        created_at=assistant_message.created_at,
    )


def history_dicts(history: list[Message]) -> list[dict]:
    return [{"role": message.role, "content": message.content} for message in history]
