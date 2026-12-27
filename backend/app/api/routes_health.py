from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.api_schemas import ProviderStatusResponse

router = APIRouter(tags=["health"])


def build_provider_status() -> dict:
    cfg = get_settings()
    dialect = "postgresql" if "postgres" in cfg.database_url.lower() else "sqlite"
    return {
        "stt_provider": "Groq Whisper",
        "stt_model": cfg.groq_stt_model,
        "stt_configured": cfg.groq_enabled,
        "llm_provider": "Groq Cloud",
        "llm_model": cfg.groq_llm_model,
        "llm_fallbacks": cfg.llm_model_chain[1:],
        "llm_configured": cfg.groq_enabled,
        "tts_default_provider": "browser",
        "sarvam_available": cfg.sarvam_enabled,
        "sarvam_model": cfg.sarvam_tts_model if cfg.sarvam_enabled else None,
        "database_dialect": dialect,
        "max_call_duration_seconds": cfg.max_call_duration_seconds,
        "zero_cost_mode": True,
    }


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "aria-aura-skincare-backend",
        "database_connected": db_ok,
        "providers": build_provider_status(),
    }


@router.get("/api/config/providers", response_model=ProviderStatusResponse)
def get_provider_status():
    return build_provider_status()
