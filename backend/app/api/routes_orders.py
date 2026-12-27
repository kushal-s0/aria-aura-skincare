from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_workspace
from app.repositories.order_repo import OrderRepository
from app.schemas.api_schemas import OrderResponse
from app.services.seed_service import ensure_workspace_seeded
from app.tools.normalizer import normalize_order_id

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get("", response_model=List[OrderResponse])
def list_orders(
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    return OrderRepository(db).list_by_workspace(workspace_id)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    normalized = normalize_order_id(order_id) or order_id.upper()
    order = OrderRepository(db).get_by_order_id(workspace_id, normalized)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order {normalized} not found in this workspace.")
    return order
