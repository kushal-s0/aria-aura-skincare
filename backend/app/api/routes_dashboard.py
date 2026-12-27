from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes_calls import _serialize_call
from app.core.database import get_db
from app.core.security import require_workspace
from app.repositories.call_repo import CallRepository
from app.schemas.api_schemas import DashboardMetricsResponse
from app.services.seed_service import ensure_workspace_seeded

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/metrics", response_model=DashboardMetricsResponse)
def get_dashboard_metrics(
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    metrics = CallRepository(db).compute_dashboard_metrics(workspace_id)
    metrics["follow_up_calls"] = [_serialize_call(c) for c in metrics["follow_up_calls"]]
    return DashboardMetricsResponse(**metrics)
