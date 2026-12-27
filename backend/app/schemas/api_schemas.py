from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

ToneType = Literal["Friendly", "Formal", "Empathetic"]
LanguageType = Literal["Auto-detect", "English", "Hindi", "Hinglish"]
ReplyLengthType = Literal["Short", "Detailed"]


class WorkspaceBootstrapResponse(BaseModel):
    workspace_id: str
    workspace_token: str
    created: bool
    providers: Dict[str, Any]


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    order_id: str
    customer_name: str
    phone_last_four: str
    item_name: str
    value_inr: int
    payment_method: str
    status: str
    courier: Optional[str] = None
    tracking_number: Optional[str] = None
    delivery_notes: Optional[str] = None
    days_since_delivery: Optional[int] = None
    hours_since_order: Optional[int] = None
    expected_in_days: Optional[int] = None
    updated_at: datetime


class VoiceSettingsPayload(BaseModel):
    speed: float = Field(default=1.0, ge=0.7, le=1.3)
    tone: ToneType = "Friendly"
    voice_id: str = Field(default="browser-auto-primary", min_length=1, max_length=160)
    voice_label: str = Field(default="Auto English/Hindi (Default)", min_length=1, max_length=160)
    language: LanguageType = "Auto-detect"
    reply_length: ReplyLengthType = "Short"
    custom_instructions: str = Field(default="", max_length=1000)
    silence_checkin_seconds: int = Field(default=12, ge=5, le=60)
    silence_end_seconds: int = Field(default=26, ge=10, le=120)

    @field_validator("silence_end_seconds")
    @classmethod
    def ensure_end_after_checkin(cls, v: int, info) -> int:
        checkin = info.data.get("silence_checkin_seconds", 12)
        if v <= checkin + 2:
            raise ValueError("Silence end timeout must be at least 3 seconds greater than check-in timeout.")
        return v


class VoiceSettingsResponse(VoiceSettingsPayload):
    updated_at: datetime
    policy_warnings: List[str] = Field(default_factory=list)


class ResetDemoResponse(BaseModel):
    message: str
    orders_restored: int
    orders: List[OrderResponse]


class TranscriptItem(BaseModel):
    speaker: Literal["customer", "aria", "system"]
    text: str
    timestamp: str
    language: Optional[str] = None
    latency_ms: Optional[float] = None
    interrupted: bool = False


class ToolLogItem(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    result: Dict[str, Any]
    success: bool
    timestamp: str
    duration_ms: float = 0.0


class HandoffCard(BaseModel):
    customer_name: Optional[str] = None
    order_id: Optional[str] = None
    reason: str
    summary: str
    verification_status: str
    timestamp: str
    simulated: bool = True
    notice: str = "Simulated handoff for demo purposes — no real human agent was contacted."


class CallRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    call_id: str
    customer_intent: str
    order_id: Optional[str] = None
    customer_verified: bool
    resolution_status: str
    tools_used: List[str]
    handed_off_to_human: bool
    language: str
    customer_sentiment: str
    voice_settings: Dict[str, Any]
    initial_voice_settings: Dict[str, Any]
    settings_changes: List[Dict[str, Any]]
    call_summary: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_seconds: float
    avg_latency_ms: Optional[float] = None
    median_latency_ms: Optional[float] = None
    transcript: List[Dict[str, Any]]
    tool_logs: List[Dict[str, Any]]
    latencies_ms: List[float]
    verification_outcome: Optional[str] = None
    cancellation_outcome: Optional[str] = None
    handoff_details: Optional[Dict[str, Any]] = None
    ended_reason: str = "completed"


class CallListResponse(BaseModel):
    total: int
    calls: List[CallRecordResponse]


class DashboardMetricsResponse(BaseModel):
    total_calls: int
    resolved_calls: int
    resolution_rate: float
    human_handoffs: int
    needs_follow_up: int
    avg_response_latency_ms: Optional[float] = None
    median_response_latency_ms: Optional[float] = None
    avg_call_duration_seconds: float
    top_intents: List[Dict[str, Any]]
    call_volume_over_time: List[Dict[str, Any]]
    resolution_breakdown: List[Dict[str, Any]]
    language_distribution: List[Dict[str, Any]]
    follow_up_calls: List[CallRecordResponse]


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    language: str = "en-IN"
    voice_id: str = "anushka"
    speed: float = Field(default=1.0, ge=0.7, le=1.3)


class ProviderStatusResponse(BaseModel):
    stt_provider: str
    stt_model: str
    stt_configured: bool
    llm_provider: str
    llm_model: str
    llm_fallbacks: List[str]
    llm_configured: bool
    tts_default_provider: str
    sarvam_available: bool
    sarvam_model: Optional[str] = None
    database_dialect: str
    max_call_duration_seconds: int
    zero_cost_mode: bool = True
