from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import User
from ..services import dashboard_service
from ..utils.dependencies import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview")
def get_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return dashboard_service.overview(db, user)


@router.get("/activity")
def get_activity(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return dashboard_service.activity(db, user, limit)


@router.get("/analytics")
def get_analytics(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return dashboard_service.analytics(db, user)
