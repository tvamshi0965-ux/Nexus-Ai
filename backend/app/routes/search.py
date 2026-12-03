import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import SessionLocal, get_db
from ..models.search_record import SearchRecord
from ..models.user import User
from ..schemas.search import (
    SearchAnalyzeRequest,
    SearchAnalyzeResponse,
    SearchAnswerResponse,
    SearchHistoryItem,
    SearchHistoryResponse,
    SearchRecordDetail,
    SearchRequest,
    SearchSource,
)
from ..services import chat_service, query_analyzer, search_service
from ..services.ai_service import ai_service
from ..utils.dependencies import get_current_user
from ..utils.error_handler import AppError, ConversationNotFoundError
from ..utils.rate_limit import limiter

router = APIRouter(prefix="/api/search", tags=["search"])


def _record_to_history(record: SearchRecord) -> SearchHistoryItem:
    sources = record.sources or []
    return SearchHistoryItem(
        id=record.id,
        conversation_id=record.conversation_id,
        message=record.message,
        mode=record.mode,
        status=record.status,
        queries=record.queries or [],
        source_count=len(sources),
        answer_preview=(record.answer or "")[:160] or None,
        created_at=record.created_at,
    )


@router.post("/analyze", response_model=SearchAnalyzeResponse)
@limiter.limit(settings.search_rate_limit)
def analyze_search(
    request: Request,
    payload: SearchAnalyzeRequest,
) -> SearchAnalyzeResponse:
    analysis = query_analyzer.analyze(payload.message, payload.mode)
    return SearchAnalyzeResponse(**analysis)


@router.post("/web")
@limiter.limit(settings.search_rate_limit)
def web_search_only(request: Request, payload: SearchRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    analysis = query_analyzer.analyze(payload.message, payload.mode)
    sources: list[SearchSource] = []
    if analysis["needs_search"] and settings.web_search_enabled:
        _, sources, _ = search_service.retrieve(analysis["queries"])
    return {"queries": analysis["queries"], "sources": [source.model_dump() for source in sources]}


@router.post("/answer", response_model=SearchAnswerResponse)
@limiter.limit(settings.search_rate_limit)
def search_answer(
    request: Request,
    payload: SearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SearchAnswerResponse:
    prepared, analysis, _entries, sources, context = search_service.prepare_search(db, user.id, payload)
    requires_search = bool(analysis["needs_search"])
    answer = search_service.generate_search_answer(prepared, context, payload.response_style, payload.mode, requires_search)
    persisted_answer = search_service.with_source_footer(answer, sources)
    assistant_message = chat_service.complete_chat(db, user.id, prepared.conversation_id, persisted_answer, prepared.last_assistant_id)
    record = search_service.save_search_record(db, user.id, prepared, payload, analysis, sources, persisted_answer)
    return SearchAnswerResponse(
        conversation_id=prepared.conversation_id,
        answer=persisted_answer,
        sources=sources,
        search_id=record.id,
        assistant_message_id=assistant_message.id,
        user_message_id=prepared.user_message_id,
        created_at=assistant_message.created_at,
    )


@router.post("/stream")
@limiter.limit(settings.search_rate_limit)
def search_stream(
    request: Request,
    payload: SearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    prepared, analysis, _entries, sources, context = search_service.prepare_search(db, user.id, payload)
    requires_search = bool(analysis["needs_search"])
    conversation_id = prepared.conversation_id
    user_message_id = prepared.user_message_id
    source_payload = [source.model_dump() for source in sources]

    def event_stream():
        accumulated = ""
        try:
            for status in ["analyzing", "searching", "fetching", "generating"]:
                yield f"data: {json.dumps({'status': status})}\n\n"

            for chunk in search_service.stream_search_answer(prepared, context, payload.response_style, payload.mode, requires_search):
                accumulated += chunk
                yield f"data: {json.dumps({'delta': chunk})}\n\n"

            persist_db = SessionLocal()
            try:
                persisted_answer = search_service.with_source_footer(accumulated, sources)
                assistant_message = chat_service.complete_chat(persist_db, user.id, conversation_id, persisted_answer, None)
                record = search_service.save_search_record(persist_db, user.id, prepared, payload, analysis, sources, persisted_answer)
                yield f"data: {json.dumps({'done': True, 'conversation_id': conversation_id, 'assistant_message_id': assistant_message.id, 'user_message_id': user_message_id, 'sources': source_payload, 'search_id': record.id, 'answer': persisted_answer})}\n\n"
            finally:
                persist_db.close()
        except AppError as exc:
            yield f"data: {json.dumps({'error': exc.detail})}\n\n"
        except Exception:
            yield f"data: {json.dumps({'error': 'Unexpected search error. Please try again.'})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/history", response_model=SearchHistoryResponse)
def search_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> SearchHistoryResponse:
    records = (
        db.query(SearchRecord)
        .filter(SearchRecord.user_id == user.id)
        .order_by(SearchRecord.created_at.desc())
        .limit(50)
        .all()
    )
    return SearchHistoryResponse(items=[_record_to_history(record) for record in records])


@router.get("/sources/{search_id}", response_model=SearchRecordDetail)
def search_sources(search_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> SearchRecordDetail:
    record = search_service.get_search_record(db, user.id, search_id)
    if not record:
        raise ConversationNotFoundError("Search record not found")
    return SearchRecordDetail(
        id=record.id,
        conversation_id=record.conversation_id,
        message=record.message,
        mode=record.mode,
        queries=record.queries or [],
        sources=record.sources or [],
        answer=record.answer,
        status=record.status,
        error=record.error,
        created_at=record.created_at,
    )
