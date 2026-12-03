from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.conversation import Conversation
from ..models.document import Document
from ..models.message import Message
from ..models.user import User
from ..services import notification_service


def _message_query(db: Session, user_id: str):
    return db.query(Message).join(Conversation, Message.conversation_id == Conversation.id).filter(Conversation.user_id == user_id)


def _count_messages(db: Session, user_id: str, role: str | None = None):
    query = _message_query(db, user_id)
    if role:
        query = query.filter(Message.role == role)
    return query.count()


def overview(db: Session, user: User) -> dict:
    conversations = db.query(Conversation).filter(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc()).all()
    documents = db.query(Document).filter(Document.user_id == user.id).order_by(Document.created_at.desc()).all()
    total_messages = _count_messages(db, user.id)
    messages_sent = _count_messages(db, user.id, "user")
    ai_responses = _count_messages(db, user.id, "assistant")

    recent_conversations = []
    for conversation in conversations[:5]:
        recent_conversations.append({
            "id": conversation.id,
            "title": conversation.title,
            "updated_at": conversation.updated_at,
            "created_at": conversation.created_at,
            "message_count": db.query(Message).filter(Message.conversation_id == conversation.id).count(),
        })

    recent_documents = [
        {
            "id": document.id,
            "filename": document.filename,
            "status": document.status,
            "size_bytes": document.size_bytes,
            "page_count": document.page_count,
            "created_at": document.created_at,
        }
        for document in documents[:5]
    ]

    return {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "profile_image": user.profile_image,
            "created_at": user.created_at,
        },
        "stats": {
            "total_conversations": len(conversations),
            "total_messages": total_messages,
            "messages_sent": messages_sent,
            "ai_responses": ai_responses,
            "total_documents": len(documents),
            "unread_notifications": notification_service.unread_count(db, user.id),
        },
        "recent_conversations": recent_conversations,
        "recent_documents": recent_documents,
        "account_created_at": user.created_at,
    }


def activity(db: Session, user: User, limit: int = 20) -> dict:
    message_rows = (
        _message_query(db, user.id)
        .with_entities(Message.role, Message.content, Message.created_at, Conversation.title)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )
    document_rows = (
        db.query(Document.filename, Document.status, Document.created_at)
        .filter(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
        .limit(limit)
        .all()
    )

    events = []
    for role, content, created_at, title in message_rows:
        events.append({
            "type": "message",
            "actor": role,
            "text": (content or "")[:140],
            "conversation_title": title,
            "created_at": created_at,
        })
    for filename, status, created_at in document_rows:
        events.append({
            "type": "document",
            "actor": "system",
            "text": f"{filename} ({status})",
            "conversation_title": None,
            "created_at": created_at,
        })
    events.sort(key=lambda item: item["created_at"] or datetime.min, reverse=True)
    return {"activity": events[:limit]}


def _bucket_counts(rows, key_func) -> dict:
    counts = defaultdict(int)
    for row in rows:
        counts[key_func(row)] += 1
    return dict(counts)


def analytics(db: Session, user: User) -> dict:
    now = datetime.utcnow()
    since_30 = now - timedelta(days=30)
    since_180 = now - timedelta(days=180)

    message_rows = (
        _message_query(db, user.id)
        .with_entities(Message.role, Message.created_at)
        .filter(Message.created_at >= since_180)
        .all()
    )
    conversation_rows = (
        db.query(Conversation.created_at)
        .filter(Conversation.user_id == user.id, Conversation.created_at >= since_180)
        .all()
    )
    document_rows = db.query(Document.status, Document.created_at).filter(Document.user_id == user.id).all()

    daily_messages = defaultdict(int)
    daily_responses = defaultdict(int)
    for role, created_at in message_rows:
        if not created_at:
            continue
        day = created_at.date().isoformat()
        daily_messages[day] += 1
        if role == "assistant":
            daily_responses[day] += 1

    daily_series = []
    for offset in range(29, -1, -1):
        day = (now - timedelta(days=offset)).date().isoformat()
        daily_series.append({"date": day, "messages": daily_messages.get(day, 0), "responses": daily_responses.get(day, 0)})

    weekly_conversations = defaultdict(int)
    for (created_at,) in conversation_rows:
        if created_at:
            week = created_at.isocalendar()[:2]
            weekly_conversations[f"{week[0]}-W{week[1]:02d}"] += 1
    weekly_series = [{"week": week, "conversations": count} for week, count in sorted(weekly_conversations.items())[-8:]]

    monthly_messages = defaultdict(int)
    for _, created_at in message_rows:
        if created_at:
            monthly_messages[created_at.strftime("%Y-%m")] += 1
    monthly_series = [{"month": month, "messages": count} for month, count in sorted(monthly_messages.items())[-6:]]

    top_days = sorted(
        ({"date": day, "messages": count} for day, count in daily_messages.items() if day >= since_30.date().isoformat()),
        key=lambda item: item["messages"],
        reverse=True,
    )[:5]

    documents_by_status = defaultdict(int)
    for status, _ in document_rows:
        documents_by_status[status] += 1

    return {
        "totals": {
            "conversations": db.query(Conversation).filter(Conversation.user_id == user.id).count(),
            "messages": _count_messages(db, user.id),
            "ai_responses": _count_messages(db, user.id, "assistant"),
            "documents": db.query(Document).filter(Document.user_id == user.id).count(),
        },
        "daily": daily_series,
        "weekly": weekly_series,
        "monthly": monthly_series,
        "top_active_days": top_days,
        "documents_by_status": dict(documents_by_status),
    }
