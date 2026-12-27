from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_workspace
from app.policies.brand_policies import sanitize_custom_instructions
from app.repositories.settings_repo import SettingsRepository
from app.schemas.api_schemas import VoiceSettingsPayload, VoiceSettingsResponse
from app.services.seed_service import ensure_workspace_seeded

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _to_response(setting) -> VoiceSettingsResponse:
    _, warnings = sanitize_custom_instructions(setting.custom_instructions or "")
    return VoiceSettingsResponse(
        speed=float(setting.speed),
        tone=setting.tone,
        voice_id=setting.voice_id,
        voice_label=setting.voice_label,
        language=setting.language,
        reply_length=setting.reply_length,
        custom_instructions=setting.custom_instructions or "",
        silence_checkin_seconds=int(setting.silence_checkin_seconds),
        silence_end_seconds=int(setting.silence_end_seconds),
        updated_at=setting.updated_at,
        policy_warnings=warnings,
    )


@router.get("", response_model=VoiceSettingsResponse)
def get_voice_settings(
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    setting = SettingsRepository(db).get_or_create(workspace_id)
    return _to_response(setting)


@router.put("", response_model=VoiceSettingsResponse)
def update_voice_settings(
    payload: VoiceSettingsPayload,
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    setting = SettingsRepository(db).update(workspace_id, payload.model_dump())
    return _to_response(setting)


@router.post("/reset", response_model=VoiceSettingsResponse)
def reset_voice_settings(
    workspace_id: str = Depends(require_workspace),
    db: Session = Depends(get_db),
):
    ensure_workspace_seeded(db, workspace_id)
    setting = SettingsRepository(db).reset(workspace_id)
    return _to_response(setting)
