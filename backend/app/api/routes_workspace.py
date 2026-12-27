from typing import Optional

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.api.routes_health import build_provider_status
from app.core.database import get_db
from app.core.security import (
    generate_workspace_credentials,
    require_workspace,
    verify_workspace_token,
)
from app.schemas.api_schemas import OrderResponse, ResetDemoResponse, WorkspaceBootstrapResponse
from app.services.seed_service import ensure_workspace_seeded, reset_workspace_demo_orders

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


@router.post("/bootstrap", response_model=WorkspaceBootstrapResponse)
def bootstrap_workspace(
    db: Session = Depends(get_db),
    x_workspace_id: Optional[str] = Header(default=None, alias="X-Workspace-Id"),
    x_workspace_token: Optional[str] = Header(default=None, alias="X-Workspace-Token"),
):
    if verify_workspace_token(x_workspace_id, x_workspace_token):
        assert x_workspace_id is not None and x_workspace_token is not None
        created = ensure_workspace_seeded(db, x_workspace_id)
        return WorkspaceBootstrapResponse(
            workspace_id=x_workspace_id,
            workspace_token=x_workspace_token,
            created=created,
            providers=build_provider_status(),
        )

    ws_id, ws_token = generate_workspace_credentials()
    ensure_workspace_seeded(db, ws_id)
    return WorkspaceBootstrapResponse(
        workspace_id=ws_id,
        workspace_token=ws_token,
        created=True,
        providers=build_provider_status(),
    )


@router.post("/reset-demo", response_model=ResetDemoResponse)
def reset_demo_data(
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    orders = reset_workspace_demo_orders(db, workspace_id)
    return ResetDemoResponse(
        message="All 6 Aura Skincare demo orders have been restored to their initial state.",
        orders_restored=len(orders),
        orders=[OrderResponse.model_validate(o) for o in orders],
    )
