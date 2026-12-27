# Technical Interview Guide — Aria (Aura Skincare)

A crisp reference summarizing how the actual codebase works and how to answer likely technical questions during the Datastraw interview.

## 1. End-to-End Architecture Walk-Through (60-second pitch)
"I built **Aria**, a hands-free multilingual AI voice agent for Aura Skincare on a strictly ₹0 stack. In Chrome, Silero VAD detects when the user starts and stops speaking, encodes 16 kHz WAV audio, and sends it over a WebSocket to FastAPI. The backend runs Groq Whisper for multilingual STT, rebuilds a policy-locked system prompt with live manager voice settings, calls Groq's active tool-calling models (`openai/gpt-oss-20b` with fallback to `qwen/qwen3.8-27b` and `openai/gpt-oss-120b`), executes verified server-side tools against SQLite or Supabase PostgreSQL, and sends sentence-split replies back to Chrome's SpeechSynthesis queue. Real end-of-speech to first-audible-audio latency is measured in the browser, phone verification digits are redacted before persistence, and Option A's Manager Dashboard computes all KPIs directly from real call records."

## 2. Likely Technical Questions & Grounded Answers

**Q: How do you prevent the LLM from cancelling an order without confirmation or cancelling a Shipped order?**  
A: We enforce it deterministically in `backend/app/tools/executor.py`, not just in the prompt. Before `cancel_order` updates the DB, it checks four server-side invariants: (1) order was verified in `session.verified_orders` during *this* call, (2) live DB status equals `'Processing'`, (3) Aria actually asked a confirmation question mentioning that exact `order_id` on a prior turn (`is_cancellation_confirmation_question`), and the customer answered clearly affirmative (`detect_cancellation_confirmation`), and (4) the DB update itself uses an atomic conditional `UPDATE ... WHERE status = 'Processing'`. Duplicate or concurrent calls safely return `ALREADY_CANCELLED` or `CONCURRENT_STATUS_CHANGE`.

**Q: How do you handle prompt injection in Manager Custom Instructions?**  
A: `sanitize_custom_instructions()` in `backend/app/policies/brand_policies.py` treats custom instructions as untrusted data. Lines attempting to override refunds/returns/cancellations, medical advice, shipping/COD limits, verification requirements, or leak secrets are stripped before reaching the system prompt, and warnings are surfaced in the UI. On top of that, the prompt explicitly marks Custom Notes as lower priority than brand policies, and backend tools enforce authoritative rules anyway.

**Q: How do spoken Hindi/Hinglish order IDs and phone digits work?**  
A: `backend/app/tools/normalizer.py` maps Devanagari numerals (`०–९`), Hindi words (`एक`, `चार`, `double one seven seven`, `chaar teen do ek`), and English spoken words into normalized `ORD-XXX` IDs and exact 4-digit strings before verification.

**Q: How does barge-in avoid Aria interrupting herself via echo?**  
A: Three layers: (1) `getUserMedia` enables hardware `echoCancellation: true` and `noiseSuppression: true`, (2) Silero VAD uses a raised `positiveSpeechThreshold: 0.65` and `minSpeechMs: 260` to ignore brief clicks/background noise, and (3) `triggerBargeIn()` enforces a 380 ms grace window after Aria starts speaking. When a genuine interruption occurs, the browser cancels `speechSynthesis` immediately and sends `barge_in` over WebSocket so the backend cancels the in-flight `asyncio.Task` and marks the turn ID stale.

**Q: Why HMAC-signed workspaces instead of login or global demo tables?**  
A: Zero-login keeps evaluator friction at zero, while HMAC-signed `X-Workspace-Id` / `X-Workspace-Token` headers prevent unrelated visitors from seeing or overwriting each other's orders, voice settings, or call history. I explicitly document that a real production rollout would use OTP customer verification and authenticated manager RBAC.

**Q: Why did you choose `openai/gpt-oss-20b` instead of `llama-3.3-70b-versatile`?**  
A: Verifying Groq's live documentation showed `llama-3.3-70b-versatile` was deprecated/retired in August 2026. `openai/gpt-oss-20b` is active on Groq, supports OpenAI-compatible tool calling with `reasoning_effort="low"`, runs at ~1,000 tok/s, and sits behind a clean fallback chain (`qwen/qwen3.8-27b`, `openai/gpt-oss-120b`) to handle free-tier 429 limits gracefully.

**Q: How is latency measured honestly?**  
A: On `onSpeechEnd`, the browser stores `eosTime = performance.now()`. When the very first TTS utterance fires `onstart` (or the HTMLAudioElement fires `onplay` for optional Sarvam WAV), the browser computes `performance.now() - eosTime` and sends `client_latency` back to the backend to overwrite the server-only estimate. Zero simulated numbers.

**Q: How do you protect phone verification digits in stored transcripts?**  
A: `redact_phone_digits()` in `backend/app/core/security.py` scrubs known session digits (including spaced spoken forms like `4 3 2 1`) and 4-digit verification-context sequences before saving transcripts, tool logs, and summaries — while keeping order IDs, tracking codes, prices, and years intact.
