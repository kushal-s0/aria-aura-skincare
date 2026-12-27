from datetime import datetime, timezone
from typing import Dict, Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.db_models import VoiceSetting


def default_voice_settings_dict() -> Dict[str, Any]:
    cfg = get_settings()
    return {
        "speed": 1.0,
        "tone": "Friendly",
        "voice_id": "browser-auto-primary",
        "voice_label": "Auto English/Hindi (Default)",
        "language": "Auto-detect",
        "reply_length": "Short",
        "custom_instructions": "",
        "silence_checkin_seconds": cfg.default_silence_checkin_seconds,
        "silence_end_seconds": cfg.default_silence_end_seconds,
    }


class SettingsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create(self, workspace_id: str) -> VoiceSetting:
        setting = self.db.get(VoiceSetting, workspace_id)
        if not setting:
            defaults = default_voice_settings_dict()
            setting = VoiceSetting(workspace_id=workspace_id, **defaults)
            self.db.add(setting)
            self.db.commit()
            self.db.refresh(setting)
        return setting

    def update(self, workspace_id: str, payload: Dict[str, Any]) -> VoiceSetting:
        setting = self.get_or_create(workspace_id)
        for field in (
            "speed",
            "tone",
            "voice_id",
            "voice_label",
            "language",
            "reply_length",
            "custom_instructions",
            "silence_checkin_seconds",
            "silence_end_seconds",
        ):
            if field in payload:
                setattr(setting, field, payload[field])
        setting.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(setting)
        return setting

    def reset(self, workspace_id: str) -> VoiceSetting:
        return self.update(workspace_id, default_voice_settings_dict())

    def to_dict(self, setting: VoiceSetting) -> Dict[str, Any]:
        return {
            "speed": float(setting.speed),
            "tone": setting.tone,
            "voice_id": setting.voice_id,
            "voice_label": setting.voice_label,
            "language": setting.language,
            "reply_length": setting.reply_length,
            "custom_instructions": setting.custom_instructions or "",
            "silence_checkin_seconds": int(setting.silence_checkin_seconds),
            "silence_end_seconds": int(setting.silence_end_seconds),
        }
