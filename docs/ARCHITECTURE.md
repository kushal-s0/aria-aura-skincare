# Architecture Overview — Aria (Aura Skincare)

## 1. High-Level Design

Aria is structured as a clean two-tier modular web application with strict separation between the real-time browser audio layer and the authoritative FastAPI backend:

- **Frontend (`frontend/`)**: Handles echo-cancelled microphone capture, neural voice activity detection (Silero VAD with energy-VAD fallback), barge-in cancellation, sentence-level TTS playback queue, live EOS → first-audio latency timing, and five responsive views (`Live Agent`, `Manager Dashboard`, `Call History`, `Demo Orders`, `Voice Settings`).
- **Backend (`backend/`)**: Owns all secrets (`GROQ_API_KEY`, optional `SARVAM_API_KEY`, `DATABASE_URL`, `WORKSPACE_SECRET`), Groq Whisper STT, policy-locked prompt construction, Groq LLM tool-calling orchestration, atomic database transactions, phone-digit redaction, HMAC workspace isolation, call analytics, and persistent storage.

## 2. Security Boundaries

1. **Secret Isolation:** Zero API keys or DB credentials ever enter frontend bundles or Git.
2. **Workspace Isolation:** Every browser generates an isolated workspace via `POST /api/workspace/bootstrap`, receiving an HMAC-SHA256 signed token. All REST endpoints and WebSocket `init` handshakes verify this token with `hmac.compare_digest`.
3. **Untrusted Input Defense:**
   - Both customer utterances and manager Custom Instructions are treated as untrusted data.
   - `sanitize_custom_instructions()` strips lines matching refund/return/cancellation override patterns, medical-advice overrides, verification-bypass attempts, and prompt exfiltration attempts, surfacing warnings to the manager UI.
   - Policy enforcement lives in deterministic Python functions (`brand_policies.py` and `ToolExecutor`), not only in prompt text.
4. **PII Redaction:** `redact_phone_digits()` scrubs known session verification digits and bare/spoken 4-digit phone verification patterns before writing transcripts, tool logs, or summaries while preserving order IDs (`ORD-101`), tracking numbers (`BD-982103`), prices (`₹699`), and years (`2026`).

## 3. Real-Time WebSocket Protocol (`/ws/voice`)

### Client → Server
| Type | Purpose |
|---|---|
| `init` | Authenticates workspace, seeds defaults, creates `CALL-XXXX`, sends greeting |
| `audio_turn` | Sends base64 16 kHz mono WAV utterance after VAD end-of-speech |
| `text_turn` | Keyboard/accessibility fallback & deterministic automated testing |
| `settings_update` | Updates speed, tone, voice, language, length, custom notes mid-call |
| `barge_in` | Cancels current active turn ID & in-flight asyncio task |
| `silence_timeout` | Triggers `checkin` (once) or polite `end` |
| `client_latency` | Reports real browser-measured EOS → first audible AI output (ms) |
| `end_call` | Persists finalized redacted call record and returns summary |
| `ping` | Keep-alive heartbeat |

### Server → Client
| Type | Purpose |
|---|---|
| `session_ready` | Returns `call_id`, initial settings, greeting, policy warnings |
| `state` | Updates UI indicator (`listening`, `thinking`, `speaking`, `ended`) |
| `transcript` | Streams redacted customer utterance |
| `tool_event` | Streams real tool call & result (with phone digits redacted) |
| `order_updated` | Triggers immediate UI refresh when `cancel_order` succeeds |
| `handoff` | Displays simulated human handoff card |
| `aria_response` | Sends reply text, sentence array, model metadata, optional Sarvam WAV |
| `aria_prompt` | Sends single silence check-in message |
| `force_end` | Polite silence/max-duration wrap-up + persisted call summary |
| `call_ended` | Confirmation after graceful hangup |
| `error` | Actionable, non-crashing provider/validation error |

## 4. Database Schema

Four normalized tables (identical across SQLite and Supabase PostgreSQL):
- `workspaces` — workspace ID, timestamps, atomic `call_counter`
- `orders` — workspace-scoped 6 seeded orders with `UNIQUE(workspace_id, order_id)` and status `CHECK` constraint
- `voice_settings` — workspace-scoped persisted manager settings with range/enum `CHECK` constraints
- `call_records` — persistent structured call records, JSON transcript, tool logs, latencies, settings changes, and handoff metadata

## 5. Production Scaling Path
For 50+ concurrent calls:
- Move rate limiting and active call session state to Redis.
- Upgrade Groq tier (higher RPM/TPM) and use dedicated low-latency streaming TTS (e.g., Sarvam WebSocket TTS).
- Use PgBouncer / Supabase connection pooler with larger worker pool.
- Run horizontal FastAPI replicas behind a sticky-session load balancer.
