from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import get_db
from ..models.document import Document
from ..models.user import User
from ..repositories import document_repository as doc_repo
from ..schemas.document import DocumentResponse, DocumentStatusResponse
from ..services import document_processor, notification_service, vector_service
from ..utils.dependencies import get_current_user
from ..utils.error_handler import ValidationError
from ..utils.file_validation import validate_pdf_upload
from ..utils.rate_limit import limiter
from fastapi import Request

router = APIRouter(prefix="/api/documents", tags=["documents"])


def to_document_response(document: Document) -> DocumentResponse:
    return DocumentResponse(
        id=document.id,
        filename=document.filename,
        mime_type=document.mime_type,
        size_bytes=document.size_bytes,
        page_count=document.page_count,
        status=document.status,
        error_message=document.error_message,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.post("/upload", response_model=DocumentResponse)
@limiter.limit(settings.upload_rate_limit)
async def upload_document(
    request: Request,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentResponse:
    error = validate_pdf_upload(file)
    if error:
        raise ValidationError(error)

    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationError(f"File exceeds the {settings.max_upload_mb}MB limit")

    user_dir = Path(settings.upload_dir) / user.id
    user_dir.mkdir(parents=True, exist_ok=True)

    # Create the row first so the document ID is available for the storage path.
    document = doc_repo.create_document(
        db,
        user.id,
        file.filename or "document.pdf",
        "",
        file.content_type or "application/pdf",
        len(content),
    )
    file_path = user_dir / f"{document.id}.pdf"
    file_path.write_bytes(content)
    document.file_path = str(file_path)
    db.commit()
    db.refresh(document)

    background_tasks.add_task(document_processor.process_document, document.id)
    return to_document_response(document)


@router.get("", response_model=list[DocumentResponse])
def list_documents(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[DocumentResponse]:
    return [to_document_response(document) for document in doc_repo.list_documents(db, user.id)]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> DocumentResponse:
    return to_document_response(doc_repo.get_document(db, document_id, user.id))


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_document_status(document_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> DocumentStatusResponse:
    document = doc_repo.get_document(db, document_id, user.id)
    return DocumentStatusResponse(
        id=document.id,
        status=document.status,
        page_count=document.page_count,
        error_message=document.error_message,
    )


@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
def reprocess_document(document_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> DocumentResponse:
    document = doc_repo.get_document(db, document_id, user.id)
    doc_repo.update_status(db, document, "uploaded")
    background_tasks.add_task(document_processor.process_document, document.id)
    return to_document_response(document)


@router.delete("/{document_id}")
def delete_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    document = doc_repo.get_document(db, document_id, user.id)
    chunk_ids = [chunk.id for chunk in doc_repo.get_document_chunks(db, document.id)]
    doc_repo.delete_document(db, document)
    vector_service.delete_chunks(chunk_ids)
    notification_service.create_notification(db, user.id, "document", "Document deleted", f"{document.filename} was deleted.", {"document_id": document_id})
    return {"status": "deleted", "id": document_id}
