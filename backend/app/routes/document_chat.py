import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import SessionLocal, get_db
from ..models.user import User
from ..schemas.document_chat import DocumentChatRequest, DocumentChatResponse
from ..services import chat_service, document_chat_service
from ..services.ai_service import ai_service
from ..utils.dependencies import get_current_user
from ..utils.error_handler import AIServiceError
from ..utils.rate_limit import limiter

router = APIRouter(prefix="/api/documents", tags=["document-chat"])


@router.post("/chat", response_model=DocumentChatResponse)
@limiter.limit(settings.document_chat_rate_limit)
def document_chat(
    request: Request,
    payload: DocumentChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentChatResponse:
    return document_chat_service.send_document_chat(db, user.id, payload)


@router.post("/chat/stream")
@limiter.limit(settings.document_chat_rate_limit)
def document_chat_stream(
    request: Request,
    payload: DocumentChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    prepared, context, sources = document_chat_service.prepare_document_chat(db, user.id, payload)
    conversation_id = prepared.conversation_id
    user_message_id = prepared.user_message_id
    response_style = payload.response_style
    source_payload = [source.model_dump() for source in sources]

    def event_stream():
        accumulated = ""
        try:
            for chunk in document_chat_service.stream_answer(prepared, context, response_style):
                accumulated += chunk
                yield f"data: {json.dumps({'delta': chunk})}\n\n"

            persist_db = SessionLocal()
            try:
                assistant_message = chat_service.complete_chat(persist_db, user.id, conversation_id, accumulated, None)
                yield f"data: {json.dumps({'done': True, 'conversation_id': conversation_id, 'assistant_message_id': assistant_message.id, 'user_message_id': user_message_id, 'sources': source_payload})}\n\n"
            finally:
                persist_db.close()
        except AIServiceError as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        except Exception:
            yield f"data: {json.dumps({'error': 'Unexpected document chat error. Please try again.'})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
