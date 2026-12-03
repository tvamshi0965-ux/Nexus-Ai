from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from ..config import settings
from ..database.connection import get_db
from ..models.research_task import ResearchStep, ResearchTask
from ..models.user import User
from ..schemas.research import (
    ResearchContinueRequest,
    ResearchReportResponse,
    ResearchStartRequest,
    ResearchStepOut,
    ResearchTaskDetail,
    ResearchTaskListResponse,
    ResearchTaskOut,
)
from ..services import report_export, research_service
from ..utils.dependencies import get_current_user
from ..utils.error_handler import AppError
from ..utils.rate_limit import limiter

router = APIRouter(prefix="/api/research", tags=["research"])


def _step_out(step: ResearchStep) -> ResearchStepOut:
    return ResearchStepOut(
        id=step.id,
        step_index=step.step_index,
        stage=step.stage,
        title=step.title,
        query=step.query,
        status=step.status,
        detail=step.detail,
        sources_count=step.sources_count,
        created_at=step.created_at,
        updated_at=step.updated_at,
    )


def _task_out(task: ResearchTask) -> ResearchTaskOut:
    sources = task.sources or []
    return ResearchTaskOut(
        id=task.id,
        conversation_id=task.conversation_id,
        title=task.title,
        request=task.request,
        objective=task.objective,
        mode=task.mode,
        status=task.status,
        current_stage=task.current_stage,
        progress=task.progress,
        queries=task.queries or [],
        source_count=len(sources),
        findings=task.findings,
        report_preview=(task.report or "")[:220] or None,
        error=task.error,
        ai_requests=task.ai_requests or 0,
        created_at=task.created_at,
        updated_at=task.updated_at,
        completed_at=task.completed_at,
    )


def _task_detail(task: ResearchTask) -> ResearchTaskDetail:
    base = _task_out(task).model_dump()
    return ResearchTaskDetail(
        **base,
        plan=task.plan,
        sources=task.sources or [],
        report=task.report,
        steps=[_step_out(step) for step in (task.steps or [])],
    )


@router.post("/start", response_model=ResearchTaskOut)
@limiter.limit(settings.research_rate_limit)
def start_research(
    request: Request,
    payload: ResearchStartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResearchTaskOut:
    task = research_service.create_task(db, user.id, payload)
    return _task_out(task)


@router.get("/tasks", response_model=ResearchTaskListResponse)
def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResearchTaskListResponse:
    items, total = research_service.list_tasks(db, user.id, page, page_size)
    return ResearchTaskListResponse(items=[_task_out(task) for task in items], total=total, page=page, page_size=page_size)


@router.get("/tasks/{task_id}", response_model=ResearchTaskDetail)
def get_task(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ResearchTaskDetail:
    return _task_detail(research_service.get_task(db, user.id, task_id))


@router.get("/tasks/{task_id}/progress", response_model=ResearchTaskDetail)
def task_progress(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ResearchTaskDetail:
    return _task_detail(research_service.get_task(db, user.id, task_id))


@router.get("/tasks/{task_id}/plan")
def task_plan(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    task = research_service.get_task(db, user.id, task_id)
    return {"objective": task.objective, "plan": task.plan or [], "queries": task.queries or [], "mode": task.mode}


@router.get("/tasks/{task_id}/sources")
def task_sources(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    task = research_service.get_task(db, user.id, task_id)
    return {"sources": task.sources or [], "source_count": len(task.sources or [])}


@router.get("/tasks/{task_id}/report", response_model=ResearchReportResponse)
def task_report(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ResearchReportResponse:
    task = research_service.get_task(db, user.id, task_id)
    if not task.report:
        raise AppError("Report is not available yet", status_code=404)
    return ResearchReportResponse(task_id=task.id, title=task.title, report=task.report, sources=task.sources or [], completed_at=task.completed_at)


@router.post("/tasks/{task_id}/cancel", response_model=ResearchTaskOut)
def cancel_task(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ResearchTaskOut:
    return _task_out(research_service.cancel_task(db, user.id, task_id))


@router.post("/tasks/{task_id}/continue", response_model=ResearchTaskOut)
def continue_task(
    task_id: str,
    payload: ResearchContinueRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ResearchTaskOut:
    task = research_service.continue_task(db, user.id, task_id, payload.message if payload else None)
    return _task_out(task)


@router.post("/tasks/{task_id}/retry", response_model=ResearchTaskOut)
def retry_task(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ResearchTaskOut:
    return _task_out(research_service.retry_task(db, user.id, task_id))


@router.delete("/tasks/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    research_service.delete_task(db, user.id, task_id)
    return {"deleted": True}


@router.get("/tasks/{task_id}/export")
def export_task(task_id: str, format: str = Query("md", pattern="^(md|html|pdf|docx)$"), db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    task = research_service.get_task(db, user.id, task_id)
    if not task.report:
        raise AppError("Report is not available yet", status_code=404)
    try:
        content, media_type, filename = report_export.export_report(task.title, task.report, task.sources or [], format)
    except Exception as exc:
        raise AppError(f"Export failed: {exc}", status_code=500)
    return Response(content=content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
