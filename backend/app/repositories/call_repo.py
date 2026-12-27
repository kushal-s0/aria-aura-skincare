import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models.db_models import CallRecord, Workspace


class CallRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def next_call_id(self, workspace_id: str) -> str:
        ws = self.db.get(Workspace, workspace_id)
        if not ws:
            raise ValueError(f"Workspace {workspace_id} not found")
        ws.call_counter = (ws.call_counter or 0) + 1
        ws.last_active_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(ws)
        return f"CALL-{ws.call_counter:04d}"

    def save_record(self, workspace_id: str, data: Dict[str, Any]) -> CallRecord:
        existing = self.db.scalar(
            select(CallRecord).where(
                CallRecord.workspace_id == workspace_id,
                CallRecord.call_id == data["call_id"],
            )
        )
        if existing:
            for k, v in data.items():
                if k != "workspace_id":
                    setattr(existing, k, v)
            record = existing
        else:
            record = CallRecord(workspace_id=workspace_id, **data)
            self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_call(self, workspace_id: str, call_id: str) -> Optional[CallRecord]:
        stmt = select(CallRecord).where(CallRecord.workspace_id == workspace_id, CallRecord.call_id == call_id)
        return self.db.scalar(stmt)

    def list_calls(
        self,
        workspace_id: str,
        search: Optional[str] = None,
        intent: Optional[str] = None,
        resolution: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 100,
    ) -> List[CallRecord]:
        stmt = select(CallRecord).where(CallRecord.workspace_id == workspace_id)

        if intent and intent.upper() != "ALL":
            stmt = stmt.where(CallRecord.customer_intent == intent.upper())
        if resolution and resolution.upper() != "ALL":
            stmt = stmt.where(CallRecord.resolution_status == resolution.upper())
        if date_from:
            try:
                dt_from = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                if dt_from.tzinfo is None:
                    dt_from = dt_from.replace(tzinfo=timezone.utc)
                stmt = stmt.where(CallRecord.started_at >= dt_from)
            except ValueError:
                pass
        if date_to:
            try:
                dt_to = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
                if dt_to.tzinfo is None:
                    dt_to = dt_to.replace(tzinfo=timezone.utc)
                # Inclusive end-of-day if date-only string
                if len(date_to.strip()) == 10:
                    dt_to = dt_to + timedelta(days=1)
                stmt = stmt.where(CallRecord.started_at <= dt_to)
            except ValueError:
                pass
        if search and search.strip():
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    CallRecord.call_id.ilike(like),
                    CallRecord.order_id.ilike(like),
                    CallRecord.customer_intent.ilike(like),
                    CallRecord.call_summary.ilike(like),
                )
            )

        stmt = stmt.order_by(desc(CallRecord.started_at)).limit(max(1, min(limit, 500)))
        return list(self.db.scalars(stmt).all())

    def compute_dashboard_metrics(self, workspace_id: str) -> Dict[str, Any]:
        records = self.list_calls(workspace_id, limit=500)
        total = len(records)
        if total == 0:
            return {
                "total_calls": 0,
                "resolved_calls": 0,
                "resolution_rate": 0.0,
                "human_handoffs": 0,
                "needs_follow_up": 0,
                "avg_response_latency_ms": None,
                "median_response_latency_ms": None,
                "avg_call_duration_seconds": 0.0,
                "top_intents": [],
                "call_volume_over_time": [],
                "resolution_breakdown": [],
                "language_distribution": [],
                "follow_up_calls": [],
            }

        resolved = sum(1 for r in records if r.resolution_status == "RESOLVED")
        handoffs = sum(1 for r in records if r.handed_off_to_human)
        follow_ups = [r for r in records if r.resolution_status == "NEEDS_FOLLOW_UP" or r.handed_off_to_human]

        all_latencies: List[float] = []
        for r in records:
            for val in (r.latencies_ms or []):
                if isinstance(val, (int, float)) and val >= 0:
                    all_latencies.append(float(val))

        avg_latency = round(statistics.mean(all_latencies), 1) if all_latencies else None
        median_latency = round(statistics.median(all_latencies), 1) if all_latencies else None
        avg_duration = round(statistics.mean([float(r.duration_seconds or 0.0) for r in records]), 1)

        intent_counts = Counter(r.customer_intent or "GENERAL_INQUIRY" for r in records)
        top_intents = [
            {"intent": k, "count": v}
            for k, v in intent_counts.most_common(8)
        ]

        res_counts = Counter(r.resolution_status or "NEEDS_FOLLOW_UP" for r in records)
        resolution_breakdown = [
            {"status": k, "count": v}
            for k, v in res_counts.items()
        ]

        lang_counts = Counter(r.language or "English" for r in records)
        language_distribution = [
            {"language": k, "count": v}
            for k, v in lang_counts.most_common()
        ]

        # Call volume grouped by YYYY-MM-DD (UTC)
        by_day: Dict[str, int] = defaultdict(int)
        for r in records:
            dt = r.started_at
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            by_day[dt.strftime("%Y-%m-%d")] += 1
        call_volume_over_time = [
            {"date": day, "calls": by_day[day]}
            for day in sorted(by_day.keys())
        ]

        return {
            "total_calls": total,
            "resolved_calls": resolved,
            "resolution_rate": round((resolved / total) * 100, 1),
            "human_handoffs": handoffs,
            "needs_follow_up": len(follow_ups),
            "avg_response_latency_ms": avg_latency,
            "median_response_latency_ms": median_latency,
            "avg_call_duration_seconds": avg_duration,
            "top_intents": top_intents,
            "call_volume_over_time": call_volume_over_time,
            "resolution_breakdown": resolution_breakdown,
            "language_distribution": language_distribution,
            "follow_up_calls": follow_ups[:25],
        }
