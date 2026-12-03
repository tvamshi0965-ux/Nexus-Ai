import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import SessionLocal, get_db
from ..schemas.chat import ChatRequest, ChatResponse
from ..services import chat_service
from ..services.ai_service import ai_service
from ..utils.dependencies import get_current_user_id
from ..utils.error_handler import AIServiceError
from ..utils.rate_limit import limiter

router = APIRouter(prefix="/api", tags=["chat"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
        "openai_configured": settings.openai_configured,
        "database_url": settings.database_url.split("@")[-1] if "@" in settings.database_url else settings.database_url,
    }


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.rate_limit)
def chat(
    request: Request,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> ChatResponse:
    return chat_service.send_message(db, user_id, payload)


@router.post("/chat/stream")
@limiter.limit(settings.rate_limit)
def chat_stream(
    request: Request,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> StreamingResponse:
    prepared = chat_service.prepare_chat(db, user_id, payload)
    history = chat_service.history_dicts(prepared.history)
    conversation_id = prepared.conversation_id
    user_message_id = prepared.user_message_id
    last_assistant_id = prepared.last_assistant_id
    response_style = payload.response_style

    def event_stream():
        accumulated = ""
        try:
            for chunk in ai_service.stream_response(history, response_style):
                accumulated += chunk
                yield f"data: {json.dumps({'delta': chunk})}\n\n"

            persist_db = SessionLocal()
            try:
                assistant_message = chat_service.complete_chat(
                    persist_db,
                    user_id,
                    conversation_id,
                    accumulated,
                    last_assistant_id,
                )
                yield f"data: {json.dumps({'done': True, 'conversation_id': conversation_id, 'assistant_message_id': assistant_message.id, 'user_message_id': user_message_id})}\n\n"
            finally:
                persist_db.close()
        except AIServiceError as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        except Exception:
            yield f"data: {json.dumps({'error': 'Unexpected streaming error. Please try again.'})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
