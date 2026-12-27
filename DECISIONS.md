# Engineering Decisions — Aria (Aura Skincare)

> *Draft prepared for Kushal Dineshji Soni to review, verify, and personalize in his own words before final submission.*

## 1. Who Uses This System

- **Customers** (primary voice users): Shoppers calling Aura Skincare in English, Hindi, or Hinglish to check delivery status, cancel orders, ask about returns/damaged items, or request human support.
- **Support Managers**: Non-technical leads who tune Aria's speed, tone, language, reply length, and promotional custom instructions, inspect call history, and monitor real operational KPIs on the Manager Dashboard.
- **Internship Evaluators**: Assessors testing real-time voice quality, policy guardrails, tool calling, and dashboard accuracy from a public browser URL without logging in or entering API keys.

## 2. Three Key Engineering Choices (and Rejected Alternatives)

### Choice A: Browser Web Speech Synthesis (default) + Optional Sarvam AI adapter
- **Why chosen:** Strictly satisfies the ₹0 budget requirement with zero API key setup, zero credit card, zero billing risk, and instant local playback in Chrome with dynamic English/Hindi voice detection and `rate` control (`0.7x–1.3x`).
- **Alternative rejected:** ElevenLabs / OpenAI TTS (paid, credit card or per-character cost violates ₹0 budget) and mandatory Sarvam-only TTS (once free signup credits run out, evaluators would hear silence).

### Choice B: Server-side tool state machine + atomic SQL UPDATE for cancellations
- **Why chosen:** LLM prompts alone cannot guarantee security. Enforcing `verified_orders`, explicit confirmation-question tracking (`is_cancellation_confirmation_question`), clear affirmative detection (`detect_cancellation_confirmation`), and `UPDATE ... WHERE status = 'Processing'` prevents hallucinated cancellations, duplicate updates, and prompt-injection bypasses.
- **Alternative rejected:** Letting the LLM pass a `confirmed: true` boolean argument directly to `cancel_order`. A jailbroken or over-eager model could self-authorize cancellation.

### Choice C: HMAC-signed isolated demo workspaces (zero login)
- **Why chosen:** Evaluators should open the link and start speaking immediately without signing up, yet concurrent visitors must never see or cancel each other's demo orders. Server-signed `X-Workspace-Id` / `X-Workspace-Token` headers enforce strict tenant isolation on every REST and WebSocket call.
- **Alternative rejected:** Full OAuth/user login (adds friction for evaluators) or a single shared global demo database (causes collisions when multiple people test Reset Demo Data or ORD-103 cancellation simultaneously).

## 3. One Real AI Mistake Caught During Development

> **Honest note for review:** Fill in the specific issue you personally observed during testing/development. One concrete technical catch discovered while verifying live documentation in this build was:
- **Deprecated Groq Model Catch:** When checking Groq's current live documentation before coding, `llama-3.3-70b-versatile` (widely recommended in older examples and LLM priors) turned out to be retired for free/developer tiers as of August 2026. Catching this upfront prevented broken 404/deprecated calls in production and led to configuring active tool-calling models (`openai/gpt-oss-20b` with fallback chain `qwen/qwen3.8-27b` → `openai/gpt-oss-120b`).

*(Replace or expand with any bug you hit while manually testing microphone, Chrome voices, or deployment!)*

## 4. What Would Likely Break First at 50 Concurrent Calls

1. **Groq Free-Tier Rate Limits (primary bottleneck):** At ~10 RPM / 8,000 TPM / 100 RPD per model, even 5–10 concurrent active calls would trigger `429 Too Many Requests` errors well before 50 concurrent calls. Moving to a paid/Tier-2 Groq plan or self-hosted vLLM/Faster-Whisper would be required.
2. **Render Free CPU/RAM (`0.1 CPU / 512 MB RAM`):** Fifty simultaneous WebSocket connections holding audio buffers, JSON parsing, and TLS handshakes would hit memory pressure, event-loop lag, and high latency.
3. **Database Connection Pool & In-Memory State:** Active WebSocket sessions and the sliding-window rate limiter live in a single Python process memory (`pool_size=5` on SQLAlchemy). Horizontal scaling would require Redis for shared rate limits/session coordination and PgBouncer transaction pooling on PostgreSQL.
