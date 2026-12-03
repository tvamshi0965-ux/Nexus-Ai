from ..config import settings
from ..models.document import Document
from .embedding_service import get_embedding_function

_client = None
_collection = None


def get_collection():
    global _client, _collection
    if _collection is None:
        import chromadb

        _client = chromadb.PersistentClient(path=settings.chroma_dir)
        _collection = _client.get_or_create_collection(
            name=settings.chroma_collection,
            embedding_function=get_embedding_function(),
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def upsert_chunks(document: Document, chunks: list[dict]) -> None:
    if not chunks:
        return
    collection = get_collection()
    collection.upsert(
        ids=[chunk["id"] for chunk in chunks],
        documents=[chunk["content"] for chunk in chunks],
        metadatas=[
            {
                "user_id": document.user_id,
                "document_id": document.id,
                "filename": document.filename,
                "page": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
            }
            for chunk in chunks
        ],
    )


def delete_chunks(chunk_ids: list[str]) -> None:
    if not chunk_ids:
        return
    try:
        get_collection().delete(ids=chunk_ids)
    except Exception:
        pass


def query(user_id: str, query_text: str, document_ids: list[str] | None = None, top_k: int | None = None) -> list[dict]:
    collection = get_collection()
    limit = top_k or settings.rag_top_k
    fetch_k = limit * 4 if document_ids else limit

    def run(where_filter: dict | None, n: int):
        return collection.query(
            query_texts=[query_text],
            n_results=n,
            where=where_filter,
        )

    try:
        if document_ids:
            where = {"$and": [{"user_id": user_id}, {"document_id": {"$in": document_ids}}]}
        else:
            where = {"user_id": user_id}
        result = run(where, limit)
    except Exception:
        result = run({"user_id": user_id}, fetch_k)

    ids = result.get("ids", [[]])[0]
    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    rows = []
    allowed_docs = set(document_ids) if document_ids else None
    for chunk_id, content, metadata, distance in zip(ids, documents, metadatas, distances):
        meta = metadata or {}
        if meta.get("user_id") != user_id:
            continue
        if allowed_docs and meta.get("document_id") not in allowed_docs:
            continue
        score = max(0.0, 1.0 - float(distance))
        if settings.rag_similarity_threshold > 0 and score < settings.rag_similarity_threshold:
            continue
        rows.append({
            "id": chunk_id,
            "content": content or "",
            "metadata": meta,
            "distance": float(distance),
            "score": score,
        })
        if len(rows) >= limit:
            break
    return rows
