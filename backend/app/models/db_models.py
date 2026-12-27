from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    call_counter: Mapped[int] = mapped_column(Integer, default=0)

    orders: Mapped[List["Order"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    voice_setting: Mapped[Optional["VoiceSetting"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan", uselist=False
    )
    calls: Mapped[List["CallRecord"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("workspace_id", "order_id", name="uq_workspace_order"),
        CheckConstraint("length(phone_last_four) = 4", name="chk_phone_four"),
        CheckConstraint(
            "status IN ('Processing', 'Shipped', 'Out for Delivery', 'Delivered', 'Cancelled')",
            name="chk_status",
        ),
        Index("idx_orders_workspace", "workspace_id"),
        Index("idx_orders_status", "workspace_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"))
    order_id: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_last_four: Mapped[str] = mapped_column(String(4), nullable=False)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    value_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    courier: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tracking_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    delivery_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    days_since_delivery: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hours_since_order: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    expected_in_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="orders")


class VoiceSetting(Base):
    __tablename__ = "voice_settings"
    __table_args__ = (
        CheckConstraint("speed >= 0.7 AND speed <= 1.3", name="chk_speed_range"),
        CheckConstraint("tone IN ('Friendly', 'Formal', 'Empathetic')", name="chk_tone"),
        CheckConstraint("language IN ('Auto-detect', 'English', 'Hindi', 'Hinglish')", name="chk_language"),
        CheckConstraint("reply_length IN ('Short', 'Detailed')", name="chk_reply_length"),
    )

    workspace_id: Mapped[str] = mapped_column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    tone: Mapped[str] = mapped_column(String(32), default="Friendly")
    voice_id: Mapped[str] = mapped_column(String(160), default="browser-auto-primary")
    voice_label: Mapped[str] = mapped_column(String(160), default="Auto English/Hindi (Default)")
    language: Mapped[str] = mapped_column(String(32), default="Auto-detect")
    reply_length: Mapped[str] = mapped_column(String(32), default="Short")
    custom_instructions: Mapped[str] = mapped_column(Text, default="")
    silence_checkin_seconds: Mapped[int] = mapped_column(Integer, default=12)
    silence_end_seconds: Mapped[int] = mapped_column(Integer, default=26)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    workspace: Mapped["Workspace"] = relationship(back_populates="voice_setting")


class CallRecord(Base):
    __tablename__ = "call_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "call_id", name="uq_workspace_call"),
        Index("idx_calls_workspace_started", "workspace_id", "started_at"),
        Index("idx_calls_intent", "workspace_id", "customer_intent"),
        Index("idx_calls_resolution", "workspace_id", "resolution_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"))
    call_id: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_intent: Mapped[str] = mapped_column(String(64), default="GENERAL_INQUIRY")
    order_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    customer_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="NEEDS_FOLLOW_UP")
    tools_used: Mapped[List[str]] = mapped_column(JSON, default=list)
    handed_off_to_human: Mapped[bool] = mapped_column(Boolean, default=False)
    language: Mapped[str] = mapped_column(String(32), default="English")
    customer_sentiment: Mapped[str] = mapped_column(String(32), default="NEUTRAL")
    voice_settings: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    initial_voice_settings: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    settings_changes: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    call_summary: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    median_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    transcript: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    tool_logs: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    latencies_ms: Mapped[List[float]] = mapped_column(JSON, default=list)
    verification_outcome: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    cancellation_outcome: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    handoff_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    ended_reason: Mapped[str] = mapped_column(String(64), default="completed")

    workspace: Mapped["Workspace"] = relationship(back_populates="calls")
