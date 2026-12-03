from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..schemas.conversation import (
    ConversationResponse,
    DeleteResponse,
    NewConversationResponse,
    RenameConversationRequest,
)
from ..schemas.message import HistoryResponse
from ..services import chat_service
from ..utils.dependencies import get_current_user_id

router = APIRouter(prefix="/api/chat", tags=["conversations"])


@router.post("/new", response_model=NewConversationResponse)
def create_conversation(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> NewConversationResponse:
    return chat_service.create_conversation(db, user_id)


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> list[ConversationResponse]:
    return chat_service.list_conversations(db, user_id)


@router.get("/history/{conversation_id}", response_model=HistoryResponse)
def get_history(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> HistoryResponse:
    return chat_service.get_history(db, conversation_id, user_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationResponse)
def rename_conversation(
    conversation_id: str,
    payload: RenameConversationRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> ConversationResponse:
    return chat_service.rename_conversation(db, conversation_id, user_id, payload)


@router.delete("/conversations/{conversation_id}", response_model=DeleteResponse)
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> DeleteResponse:
    return chat_service.delete_conversation(db, conversation_id, user_id)
