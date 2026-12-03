from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from ..models.document import Document
from ..models.document_chunk import DocumentChunk
from ..utils.error_handler import ConversationNotFoundError, ValidationError


def create_document(
    db: Session,
    user_id: str,
    filename: str,
    file_path: str,
    mime_type: str,
    size_bytes: int,
) -> Document:
    document = Document(
        user_id=user_id,
        filename=filename,
        file_path=file_path,
        mime_type=mime_type,
        size_bytes=size_bytes,
        status="uploaded",
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def get_document(db: Session, document_id: str, user_id: str) -> Document:
    document = db.get(Document, document_id)
    if not document or document.user_id != user_id:
        raise ConversationNotFoundError("Document not found")
    return document


def list_documents(db: Session, user_id: str) -> list[Document]:
    return (
        db.query(Document)
        .filter(Document.user_id == user_id)
        .order_by(Document.created_at.desc())
        .all()
    )


def get_document_chunks(db: Session, document_id: str) -> list[DocumentChunk]:
    return (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )


def update_status(db: Session, document: Document, status: str, page_count: int | None = None, error: str | None = None) -> Document:
    if status not in {"uploaded", "processing", "completed", "failed"}:
        raise ValidationError("Invalid document status")
    document.status = status
    document.error_message = error
    if page_count is not None:
        document.page_count = page_count
    document.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(document)
    return document


def delete_document(db: Session, document: Document) -> None:
    db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()
    db.delete(document)
    db.commit()

    try:
        Path(document.file_path).unlink(missing_ok=True)
    except OSError:
        pass
