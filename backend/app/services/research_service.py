from sqlalchemy.orm import Session

from ..config import settings
from ..models.research_task import ResearchStep, ResearchTask
from ..schemas.research import ResearchStartRequest
from ..services import research_agent, research_planner
from ..utils.error_handler import AppError

ACTIVE_STATUSES = {"queued", "running"}


def _title(request: str) -> str:
    clean = " ".join(request.split()).strip()
    return clean[:120] if len(clean) > 120 else clean


def create_task(db: Session, user_id: str, payload: ResearchStartRequest) -> ResearchTask:
    if not settings.research_enabled:
        raise AppError("Research agent is disabled", status_code=503)

    active = (
        db.query(ResearchTask)
        .filter(ResearchTask.user_id == user_id, ResearchTask.status.in_(ACTIVE_STATUSES))
        .count()
    )
    if active >= settings.research_max_concurrent_per_user:
        raise AppError("Too many active research tasks. Wait for one to finish or cancel it.", status_code=429)

    plan = research_planner.build_plan(payload.message, payload.mode)
    task = ResearchTask(
        user_id=user_id,
        conversation_id=payload.conversation_id,
        title=_title(payload.message),
        request=" ".join(payload.message.split()).strip(),
        objective=plan["objective"],
        mode=payload.mode,
        plan=plan["steps"],
        queries=plan["queries"],
        status="queued",
        current_stage="queued",
        progress=0,
        sources=[],
        findings=[],
    )
    db.add(task)
    db.flush()
    for index, step in enumerate(plan["steps"], start=1):
        db.add(ResearchStep(task_id=task.id, step_index=index, stage="search", title=step.get("title", f"Step {index}"), status="pending"))
    db.commit()
    db.refresh(task)
    research_agent.start_task(task.id)
    return task


def get_task(db: Session, user_id: str, task_id: str) -> ResearchTask:
    task = db.get(ResearchTask, task_id)
    if not task or task.user_id != user_id:
        raise AppError("Research task not found", status_code=404)
    return task


def list_tasks(db: Session, user_id: str, page: int = 1, page_size: int = 20) -> tuple[list[ResearchTask], int]:
    query = db.query(ResearchTask).filter(ResearchTask.user_id == user_id)
    total = query.count()
    items = query.order_by(ResearchTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def cancel_task(db: Session, user_id: str, task_id: str) -> ResearchTask:
    task = get_task(db, user_id, task_id)
    if task.status in ACTIVE_STATUSES:
        task.status = "cancelled"
        task.current_stage = "cancelled"
        task.completed_at = task.completed_at
        db.commit()
        db.refresh(task)
    return task


def continue_task(db: Session, user_id: str, task_id: str, message: str | None = None):
    task = get_task(db, user_id, task_id)
    if message:
        follow_up = ResearchStartRequest(message=f"Continue research on: {task.request}\nFollow-up: {message}", mode=task.mode, conversation_id=task.conversation_id)
        return create_task(db, user_id, follow_up)
    if task.status in {"failed", "cancelled", "completed"}:
        task.status = "queued"
        task.error = None
        task.current_stage = "queued"
        task.completed_at = None
        db.commit()
        research_agent.start_task(task.id)
        db.refresh(task)
    return task


def retry_task(db: Session, user_id: str, task_id: str) -> ResearchTask:
    task = get_task(db, user_id, task_id)
    if task.status in ACTIVE_STATUSES:
        return task
    task.status = "queued"
    task.error = None
    task.current_stage = "queued"
    task.progress = max(0, task.progress - 20)
    task.completed_at = None
    db.commit()
    research_agent.start_task(task.id)
    db.refresh(task)
    return task


def delete_task(db: Session, user_id: str, task_id: str) -> None:
    task = get_task(db, user_id, task_id)
    if task.status in ACTIVE_STATUSES:
        task.status = "cancelled"
        db.commit()
    db.delete(task)
    db.commit()
