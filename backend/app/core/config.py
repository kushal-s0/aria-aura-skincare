from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_env: str = "development"
    app_name: str = "Aria — Aura Skincare AI Voice Support"
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Security
    workspace_secret: str = "dev-only-change-me-aria-aura-skincare-secret"
    max_call_duration_seconds: int = 600
    rate_limit_requests_per_minute: int = 60
    ws_max_audio_bytes: int = 5 * 1024 * 1024  # 5 MB safety ceiling per utterance

    # Database
    database_url: str = "sqlite:///./aria_local.db"

    # Groq (Free tier — no credit card required)
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_stt_fallback_model: str = "whisper-large-v3"
    groq_llm_model: str = "openai/gpt-oss-20b"
    groq_llm_fallback_models: str = "qwen/qwen3.8-27b,openai/gpt-oss-120b"
    groq_timeout_seconds: float = 20.0
    groq_max_retries: int = 2
    groq_max_history_messages: int = 16

    # TTS (Default zero-cost: browser Web Speech Synthesis)
    tts_provider: str = "browser"  # "browser" or "sarvam"
    sarvam_api_key: str = ""
    sarvam_tts_url: str = "https://api.sarvam.ai/text-to-speech"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_timeout_seconds: float = 12.0

    # Silence defaults
    default_silence_checkin_seconds: int = 12
    default_silence_end_seconds: int = 26

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def llm_model_chain(self) -> List[str]:
        models = [self.groq_llm_model.strip()]
        for item in self.groq_llm_fallback_models.split(","):
            name = item.strip()
            if name and name not in models:
                models.append(name)
        return models

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def sarvam_enabled(self) -> bool:
        return bool(self.sarvam_api_key.strip())

    @property
    def groq_enabled(self) -> bool:
        key = self.groq_api_key.strip()
        return bool(key) and not key.startswith("gsk_your_")


@lru_cache
def get_settings() -> Settings:
    return Settings()
