from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.db_models import Order


class OrderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_workspace(self, workspace_id: str) -> List[Order]:
        stmt = select(Order).where(Order.workspace_id == workspace_id).order_by(Order.order_id.asc())
        return list(self.db.scalars(stmt).all())

    def get_by_order_id(self, workspace_id: str, order_id: str) -> Optional[Order]:
        stmt = select(Order).where(Order.workspace_id == workspace_id, Order.order_id == order_id)
        return self.db.scalar(stmt)

    def atomic_cancel_processing_order(self, workspace_id: str, order_id: str) -> Optional[Order]:
        """
        Atomic conditional update: transitions Processing -> Cancelled only once.
        Safe against concurrent duplicate requests on both SQLite and PostgreSQL.
        """
        now = datetime.now(timezone.utc)
        stmt = (
            update(Order)
            .where(
                Order.workspace_id == workspace_id,
                Order.order_id == order_id,
                Order.status == "Processing",
            )
            .values(status="Cancelled", updated_at=now)
        )
        result = self.db.execute(stmt)
        if result.rowcount != 1:
            self.db.rollback()
            return None
        self.db.commit()
        return self.get_by_order_id(workspace_id, order_id)
