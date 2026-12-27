import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_workspace
from app.repositories.call_repo import CallRepository
from app.schemas.api_schemas import CallListResponse, CallRecordResponse
from app.services.seed_service import ensure_workspace_seeded

router = APIRouter(prefix="/api/calls", tags=["calls"])


def _serialize_call(record) -> CallRecordResponse:
    return CallRecordResponse(
        call_id=record.call_id,
        customer_intent=record.customer_intent,
        order_id=record.order_id,
        customer_verified=bool(record.customer_verified),
        resolution_status=record.resolution_status,
        tools_used=record.tools_used or [],
        handed_off_to_human=bool(record.handed_off_to_human),
        language=record.language or "English",
        customer_sentiment=record.customer_sentiment or "NEUTRAL",
        voice_settings=record.voice_settings or {},
        initial_voice_settings=record.initial_voice_settings or {},
        settings_changes=record.settings_changes or [],
        call_summary=record.call_summary or "",
        started_at=record.started_at,
        ended_at=record.ended_at,
        duration_seconds=float(record.duration_seconds or 0.0),
        avg_latency_ms=record.avg_latency_ms,
        median_latency_ms=record.median_latency_ms,
        transcript=record.transcript or [],
        tool_logs=record.tool_logs or [],
        latencies_ms=record.latencies_ms or [],
        verification_outcome=record.verification_outcome,
        cancellation_outcome=record.cancellation_outcome,
        handoff_details=record.handoff_details,
        ended_reason=record.ended_reason or "completed",
    )


@router.get("", response_model=CallListResponse)
def list_calls(
    search: Optional[str] = Query(default=None),
    intent: Optional[str] = Query(default=None),
    resolution: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    records = CallRepository(db).list_calls(
        workspace_id=workspace_id,
        search=search,
        intent=intent,
        resolution=resolution,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    calls = [_serialize_call(r) for r in records]
    return CallListResponse(total=len(calls), calls=calls)


@router.get("/{call_id}", response_model=CallRecordResponse)
def get_call_detail(
    call_id: str,
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    record = CallRepository(db).get_call(workspace_id, call_id.upper())
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Call {call_id} not found.")
    return _serialize_call(record)


@router.get("/{call_id}/export")
def export_call_json(
    call_id: str,
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    record = CallRepository(db).get_call(workspace_id, call_id.upper())
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Call {call_id} not found.")
    data = _serialize_call(record).model_dump(mode="json")
    return Response(
        content=json.dumps(data, indent=2, ensure_ascii=False),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{record.call_id}.json"'},
    )
