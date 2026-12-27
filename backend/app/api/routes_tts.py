import base64

from fastapi import APIRouter, Depends

from app.core.security import require_workspace
from app.schemas.api_schemas import TTSRequest
from app.voice.tts_service import SARVAM_VOICES, SarvamTTSService

router = APIRouter(prefix="/api/tts", tags=["tts"])


@router.get("/voices")
def list_backend_voices():
    svc = SarvamTTSService()
    return {
        "default_provider": "browser",
        "sarvam_available": svc.is_available,
        "sarvam_voices": SARVAM_VOICES if svc.is_available else [],
    }


@router.post("/synthesize")
async def synthesize_speech(
    payload: TTSRequest,
    _workspace_id: str = Depends(require_workspace),
):
    svc = SarvamTTSService()
    audio_bytes, provider_used, fallback_reason = await svc.synthesize(
        text=payload.text,
        language=payload.language,
        voice_id=payload.voice_id,
        speed=payload.speed,
    )
    if audio_bytes:
        return {
            "provider": provider_used,
            "audio_base64": base64.b64encode(audio_bytes).decode("ascii"),
            "mime_type": "audio/wav",
            "fallback_reason": None,
        }
    return {
        "provider": "browser",
        "audio_base64": None,
        "mime_type": None,
        "fallback_reason": fallback_reason,
    }
