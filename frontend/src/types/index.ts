export type ToneType = 'Friendly' | 'Formal' | 'Empathetic'
export type LanguageType = 'Auto-detect' | 'English' | 'Hindi' | 'Hinglish'
export type ReplyLengthType = 'Short' | 'Detailed'
export type CallState = 'idle' | 'connecting' | 'listening' | 'thinking' | 'speaking' | 'ended' | 'error'
export type NavPage = 'live' | 'dashboard' | 'history' | 'orders' | 'settings'

export interface ProviderStatus {
  stt_provider: string
  stt_model: string
  stt_configured: boolean
  llm_provider: string
  llm_model: string
  llm_fallbacks: string[]
  llm_configured: boolean
  tts_default_provider: string
  sarvam_available: boolean
  sarvam_model: string | null
  database_dialect: string
  max_call_duration_seconds: number
  zero_cost_mode: boolean
}

export interface WorkspaceBootstrap {
  workspace_id: string
  workspace_token: string
  created: boolean
  providers: ProviderStatus
}

export interface OrderRecord {
  order_id: string
  customer_name: string
  phone_last_four: string
  item_name: string
  value_inr: number
  payment_method: string
  status: 'Processing' | 'Shipped' | 'Out for Delivery' | 'Delivered' | 'Cancelled'
  courier: string | null
  tracking_number: string | null
  delivery_notes: string | null
  days_since_delivery: number | null
  hours_since_order: number | null
  expected_in_days: number | null
  updated_at: string
}

export interface VoiceSettings {
  speed: number
  tone: ToneType
  voice_id: string
  voice_label: string
  language: LanguageType
  reply_length: ReplyLengthType
  custom_instructions: string
  silence_checkin_seconds: number
  silence_end_seconds: number
  updated_at?: string
  policy_warnings?: string[]
}

export interface VoiceOption {
  id: string
  label: string
  provider: 'browser' | 'sarvam'
  lang: string
  detail: string
  browserVoice?: SpeechSynthesisVoice
}

export interface TranscriptEntry {
  speaker: 'customer' | 'aria' | 'system'
  text: string
  timestamp: string
  language?: string
  latency_ms?: number | null
  interrupted?: boolean
  model?: string
}

export interface ToolLogEntry {
  tool_name: string
  arguments: Record<string, unknown>
  result: Record<string, unknown>
  success: boolean
  timestamp: string
  duration_ms: number
}

export interface HandoffDetails {
  customer_name: string | null
  order_id: string | null
  reason: string
  summary: string
  verification_status: string
  timestamp: string
  simulated: boolean
  notice: string
}

export interface CallRecord {
  call_id: string
  customer_intent: string
  order_id: string | null
  customer_verified: boolean
  resolution_status: string
  tools_used: string[]
  handed_off_to_human: boolean
  language: string
  customer_sentiment: string
  voice_settings: Record<string, unknown>
  initial_voice_settings: Record<string, unknown>
  settings_changes: Array<{ timestamp: string; changes: Record<string, { from: unknown; to: unknown }> }>
  call_summary: string
  started_at: string
  ended_at: string | null
  duration_seconds: number
  avg_latency_ms: number | null
  median_latency_ms: number | null
  transcript: TranscriptEntry[]
  tool_logs: ToolLogEntry[]
  latencies_ms: number[]
  verification_outcome: string | null
  cancellation_outcome: string | null
  handoff_details: HandoffDetails | null
  ended_reason: string
}

export interface DashboardMetrics {
  total_calls: number
  resolved_calls: number
  resolution_rate: number
  human_handoffs: number
  needs_follow_up: number
  avg_response_latency_ms: number | null
  median_response_latency_ms: number | null
  avg_call_duration_seconds: number
  top_intents: Array<{ intent: string; count: number }>
  call_volume_over_time: Array<{ date: string; calls: number }>
  resolution_breakdown: Array<{ status: string; count: number }>
  language_distribution: Array<{ language: string; count: number }>
  follow_up_calls: CallRecord[]
}
