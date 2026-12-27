from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.core.exceptions import ProviderError
from app.core.security import require_workspace
from app.voice.stt_service import GroqSTTService

router = APIRouter(prefix="/api/stt", tags=["stt"])


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language_hint: Optional[str] = Form(default=None),
    _workspace_id: str = Depends(require_workspace),
):
    audio_bytes = await file.read()
    svc = GroqSTTService()
    try:
        text, model = await svc.transcribe(
            audio_bytes=audio_bytes,
            filename=file.filename or "audio.wav",
            content_type=file.content_type or "audio/wav",
            language_hint=language_hint,
        )
        return {"text": text, "model": model}
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
