from pathlib import Path

from ..config import settings
from ..database.connection import SessionLocal
from ..models.document import Document
from ..models.document_chunk import DocumentChunk
from ..repositories import document_repository as doc_repo
from . import notification_service, pdf_service, vector_service


def _split_long_text(text: str, size: int) -> list[str]:
    if len(text) <= size:
        return [text]

    sentences = [part.strip() for part in text.replace("\n", " ").split(". ") if part.strip()]
    pieces: list[str] = []
    current = ""
    for sentence in sentences or [text]:
        candidate = f"{current}. {sentence}" if current else sentence
        if len(candidate) <= size:
            current = candidate
            continue
        if current:
            pieces.append(current)
        current = sentence
        while len(current) > size:
            pieces.append(current[:size])
            current = current[size:]
    if current:
        pieces.append(current)
    return pieces or [text[:size]]


def split_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    size = size or settings.chunk_size
    overlap = settings.chunk_overlap if overlap is None else overlap
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        for piece in _split_long_text(paragraph, size):
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) <= size:
                current = candidate
                continue
            if current:
                chunks.append(current)
            current = piece
    if current:
        chunks.append(current)

    if overlap <= 0 or len(chunks) <= 1:
        return chunks

    overlapped = [chunks[0]]
    for index in range(1, len(chunks)):
        prefix = chunks[index - 1][-overlap:]
        overlapped.append(f"{prefix}\n{chunks[index]}" if prefix else chunks[index])
    return overlapped


def build_chunks(pages: list[dict]) -> list[dict]:
    chunks = []
    index = 0
    for page in pages:
        for content in split_text(page["text"]):
            if not content.strip():
                continue
            chunks.append({
                "chunk_index": index,
                "page_number": page["page_number"],
                "content": content.strip(),
            })
            index += 1
    return chunks


def process_document(document_id: str) -> None:
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if not document:
            return

        doc_repo.update_status(db, document, "processing")
        file_bytes = Path(document.file_path).read_bytes()
        extracted = pdf_service.extract_pdf(file_bytes)
        chunk_specs = build_chunks(extracted["pages"])

        old_chunks = doc_repo.get_document_chunks(db, document.id)
        vector_service.delete_chunks([chunk.id for chunk in old_chunks])
        db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()
        db.commit()

        chunk_rows = [
            DocumentChunk(
                document_id=document.id,
                chunk_index=spec["chunk_index"],
                page_number=spec["page_number"],
                content=spec["content"],
            )
            for spec in chunk_specs
        ]
        db.add_all(chunk_rows)
        db.commit()
        for row in chunk_rows:
            db.refresh(row)

        vector_service.upsert_chunks(
            document,
            [
                {
                    "id": row.id,
                    "content": row.content,
                    "page_number": row.page_number,
                    "chunk_index": row.chunk_index,
                }
                for row in chunk_rows
            ],
        )

        doc_repo.update_status(db, document, "completed", page_count=extracted["total_pages"])
        notification_service.create_notification(
            db,
            document.user_id,
            "document",
            "Document ready",
            f"{document.filename} finished processing and is ready for chat.",
            {"document_id": document.id},
        )
    except Exception as exc:
        document = db.get(Document, document_id)
        if document:
            doc_repo.update_status(db, document, "failed", error=str(exc)[:500])
            notification_service.create_notification(
                db,
                document.user_id,
                "warning",
                "Document processing failed",
                f"{document.filename} could not be processed.",
                {"document_id": document.id},
            )
    finally:
        db.close()
