import base64
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Sarvam Bulbul speakers available when optional free signup credits are configured
SARVAM_VOICES: List[Dict[str, str]] = [
    {"id": "sarvam:anushka", "speaker": "anushka", "label": "Sarvam Anushka (Warm Indian Female)", "lang": "en-IN / hi-IN"},
    {"id": "sarvam:manisha", "speaker": "manisha", "label": "Sarvam Manisha (Clear Support Female)", "lang": "en-IN / hi-IN"},
    {"id": "sarvam:vidya", "speaker": "vidya", "label": "Sarvam Vidya (Calm Indian Female)", "lang": "hi-IN / en-IN"},
    {"id": "sarvam:abhilash", "speaker": "abhilash", "label": "Sarvam Abhilash (Professional Male)", "lang": "en-IN / hi-IN"},
]

_LANG_MAP = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Hinglish": "hi-IN",
    "Auto-detect": "en-IN",
    "en-IN": "en-IN",
    "hi-IN": "hi-IN",
}


class SarvamTTSService:
    """
    Optional zero-cost-safe Sarvam AI Bulbul TTS adapter (uses free signup credits if key is provided).
    Always signals graceful fallback to browser Web Speech Synthesis if unconfigured,
    rate-limited, or out of credits. Never blocks or charges.
    """

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    @property
    def is_available(self) -> bool:
        return self.settings.sarvam_enabled

    async def synthesize(
        self,
        text: str,
        language: str = "en-IN",
        voice_id: str = "sarvam:anushka",
        speed: float = 1.0,
    ) -> Tuple[Optional[bytes], str, Optional[str]]:
        """
        Returns (audio_wav_bytes_or_none, provider_used, fallback_reason).
        """
        if not self.is_available:
            return None, "browser", "SARVAM_API_KEY not configured; using browser SpeechSynthesis (zero-cost default)."

        speaker = voice_id.replace("sarvam:", "").strip() or "anushka"
        valid_speakers = {v["speaker"] for v in SARVAM_VOICES}
        if speaker not in valid_speakers:
            speaker = "anushka"

        target_lang = _LANG_MAP.get(language, "en-IN")
        pace = max(0.7, min(1.3, float(speed)))

        headers = {
            "api-subscription-key": self.settings.sarvam_api_key.strip(),
            "Content-Type": "application/json",
        }
        payload = {
            "text": text[:1000],
            "target_language_code": target_lang,
            "speaker": speaker,
            "pace": pace,
            "model": self.settings.sarvam_tts_model,
            "speech_sample_rate": 22050,
            "enable_preprocessing": True,
        }

        try:
            async with httpx.AsyncClient(timeout=self.settings.sarvam_timeout_seconds) as client:
                resp = await client.post(self.settings.sarvam_tts_url, headers=headers, json=payload)
        except httpx.HTTPError:
            return None, "browser", "Sarvam TTS network error; fell back to browser SpeechSynthesis."

        if resp.status_code == 200:
            try:
                data = resp.json()
                audios = data.get("audios") or []
                if audios:
                    return base64.b64decode(audios[0]), "sarvam", None
            except Exception:
                pass
            return None, "browser", "Sarvam TTS returned unexpected audio payload; fell back to browser SpeechSynthesis."

        if resp.status_code in (402, 429):
            return None, "browser", "Sarvam free credits exhausted or rate-limited; automatically fell back to browser SpeechSynthesis."

        logger.warning("Sarvam TTS error", extra={"extra_fields": {"status_code": resp.status_code}})
        return None, "browser", f"Sarvam TTS returned HTTP {resp.status_code}; fell back to browser SpeechSynthesis."
