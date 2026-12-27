from datetime import datetime, timezone
from typing import List

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.db_models import Order, Workspace
from app.repositories.settings_repo import SettingsRepository

# Authoritative exact sample order seed data for Aura Skincare demo
SEED_ORDERS = [
    {
        "order_id": "ORD-101",
        "customer_name": "Priya Sharma",
        "phone_last_four": "4321",
        "item_name": "Vitamin C Serum (30ml)",
        "value_inr": 699,
        "payment_method": "Prepaid",
        "status": "Out for Delivery",
        "courier": "BlueDart",
        "tracking_number": "BD-982103",
        "delivery_notes": "Expected by 6 PM today.",
        "days_since_delivery": None,
        "hours_since_order": None,
        "expected_in_days": 0,
    },
    {
        "order_id": "ORD-102",
        "customer_name": "Rahul Verma",
        "phone_last_four": "8890",
        "item_name": "Hydrating Sunscreen SPF 50",
        "value_inr": 499,
        "payment_method": "Prepaid",
        "status": "Delivered",
        "courier": "Delhivery",
        "tracking_number": "DL-441029",
        "delivery_notes": "Delivered 14 days ago.",
        "days_since_delivery": 14,
        "hours_since_order": None,
        "expected_in_days": None,
    },
    {
        "order_id": "ORD-103",
        "customer_name": "Ananya Patel",
        "phone_last_four": "1177",
        "item_name": "Green Tea Face Wash + Toner",
        "value_inr": 850,
        "payment_method": "COD",
        "status": "Processing",
        "courier": None,
        "tracking_number": None,
        "delivery_notes": "Ordered 3 hours ago.",
        "days_since_delivery": None,
        "hours_since_order": 3,
        "expected_in_days": None,
    },
    {
        "order_id": "ORD-104",
        "customer_name": "Karan Mehta",
        "phone_last_four": "5602",
        "item_name": "Night Repair Cream",
        "value_inr": 1250,
        "payment_method": "Prepaid",
        "status": "Delivered",
        "courier": "BlueDart",
        "tracking_number": "BD-982377",
        "delivery_notes": "Delivered 3 days ago.",
        "days_since_delivery": 3,
        "hours_since_order": None,
        "expected_in_days": None,
    },
    {
        "order_id": "ORD-105",
        "customer_name": "Sneha Iyer",
        "phone_last_four": "7345",
        "item_name": "Skincare Gift Box",
        "value_inr": 2799,
        "payment_method": "Prepaid",
        "status": "Shipped",
        "courier": "Delhivery",
        "tracking_number": "DL-441506",
        "delivery_notes": "Expected in 2 days.",
        "days_since_delivery": None,
        "hours_since_order": None,
        "expected_in_days": 2,
    },
    {
        "order_id": "ORD-106",
        "customer_name": "Imran Khan",
        "phone_last_four": "2468",
        "item_name": "Rose Toner (glass bottle)",
        "value_inr": 450,
        "payment_method": "COD",
        "status": "Delivered",
        "courier": "BlueDart",
        "tracking_number": "BD-982410",
        "delivery_notes": "Delivered yesterday.",
        "days_since_delivery": 1,
        "hours_since_order": None,
        "expected_in_days": None,
    },
]


def ensure_workspace_seeded(db: Session, workspace_id: str) -> bool:
    """Create workspace if missing and seed exact orders + default voice settings."""
    ws = db.get(Workspace, workspace_id)
    created = False
    now = datetime.now(timezone.utc)
    if not ws:
        ws = Workspace(id=workspace_id, created_at=now, last_active_at=now, call_counter=0)
        db.add(ws)
        db.commit()
        created = True

        for item in SEED_ORDERS:
            db.add(Order(workspace_id=workspace_id, created_at=now, updated_at=now, **item))
        db.commit()
        SettingsRepository(db).get_or_create(workspace_id)
    else:
        ws.last_active_at = now
        db.commit()
        SettingsRepository(db).get_or_create(workspace_id)
    return created


def reset_workspace_demo_orders(db: Session, workspace_id: str) -> List[Order]:
    """Restore the exact six fictional Aura Skincare demo orders for a workspace."""
    now = datetime.now(timezone.utc)
    db.execute(delete(Order).where(Order.workspace_id == workspace_id))
    restored: List[Order] = []
    for item in SEED_ORDERS:
        order = Order(workspace_id=workspace_id, created_at=now, updated_at=now, **item)
        db.add(order)
        restored.append(order)
    db.commit()
    for order in restored:
        db.refresh(order)
    return restored
