from sqlalchemy.orm import Session

from ..models.message import Message
from ..schemas.chat import ChatRequest
from ..schemas.document_chat import DocumentChatRequest, DocumentChatResponse, DocumentSource
from ..services import chat_service, rag_service
from ..services.ai_service import ai_service

NO_CONTEXT_ANSWER = "I couldn't find relevant information in the selected documents to answer that."


def prepare_document_chat(db: Session, user_id: str, payload: DocumentChatRequest):
    chat_payload = ChatRequest(
        message=payload.message,
        conversation_id=payload.conversation_id,
        response_style=payload.response_style,
        regenerate=False,
    )
    prepared = chat_service.prepare_chat(db, user_id, chat_payload)
    context, sources = rag_service.retrieve_context(db, user_id, payload.document_ids, payload.message)
    return prepared, context, sources


def generate_answer(prepared, context: str, response_style: str | None) -> str:
    if not context:
        return NO_CONTEXT_ANSWER
    history = chat_service.history_dicts(prepared.history)
    return ai_service.generate_response(
        history,
        response_style=response_style,
        system_prompt=rag_service.build_system_prompt(context),
    )


def stream_answer(prepared, context: str, response_style: str | None):
    if not context:
        yield NO_CONTEXT_ANSWER
        return
    history = chat_service.history_dicts(prepared.history)
    yield from ai_service.stream_response(
        history,
        response_style=response_style,
        system_prompt=rag_service.build_system_prompt(context),
    )


def complete_answer(db: Session, user_id: str, prepared, answer: str) -> Message:
    return chat_service.complete_chat(db, user_id, prepared.conversation_id, answer, prepared.last_assistant_id)


def send_document_chat(db: Session, user_id: str, payload: DocumentChatRequest) -> DocumentChatResponse:
    prepared, context, sources = prepare_document_chat(db, user_id, payload)
    answer = generate_answer(prepared, context, payload.response_style)
    assistant_message = complete_answer(db, user_id, prepared, answer)
    return DocumentChatResponse(
        conversation_id=prepared.conversation_id,
        answer=answer,
        sources=sources,
        assistant_message_id=assistant_message.id,
        user_message_id=prepared.user_message_id,
        created_at=assistant_message.created_at,
    )
