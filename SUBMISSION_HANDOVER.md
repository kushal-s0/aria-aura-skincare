# Datastraw Technologies — Submission Handover Document

> **Note on template:** `Datastraw AI Voice Agent Assessment.pdf` and `DATASTRAW_SUBMISSION_HANDOVER_TEMPLATE.md` were not present in the workspace directory during implementation. This handover file includes every required submission field specified in the assessment instructions. No secret keys or credentials are included.

---

## 1. Candidate & Submission Details

| Field | Value |
|---|---|
| **Candidate Name** | Kushal Dineshji Soni |
| **Project Name** | Aria — AI Voice Customer Support Agent |
| **Mock Brand** | Aura Skincare |
| **Email To** | `ozair.shaikh@datastraw.in`, `aryan.jaiswal@datastraw.in` |
| **Email CC** | `talent@datastraw.in` |
| **Email Subject** | `AI Voice Agent Assignment - Kushal Dineshji Soni` |
| **Selected Additional Feature** | **Option A — Manager Dashboard** (100% real database-backed KPIs, Recharts visualizations, follow-up table) |
| **Public Deployed App URL** | *PENDING — Deploy frontend to Vercel Hobby & backend to Render Free using `docs/DEPLOYMENT.md`* |
| **GitHub Repository URL** | *PENDING — Push local repo to a public GitHub repository* |
| **LinkedIn Profile URL** | *ADD YOUR LINKEDIN URL BEFORE SENDING EMAIL* |

---

## 2. Budget & Zero-Cost Expenditure Report

| Item | Provider / Tier | Actual Expenditure | Credit Card Required? |
|---|---|---|---|
| Frontend Hosting | Vercel Hobby (Free Tier) | ₹0 | No |
| Backend Hosting | Render Free Web Service (Docker) | ₹0 | No |
| Database | Supabase PostgreSQL (Free) / SQLite (Local) | ₹0 | No |
| Speech-to-Text | Groq Whisper (`whisper-large-v3-turbo`, fallback `whisper-large-v3`) | ₹0 | No |
| LLM & Tool Calling | Groq Cloud (`openai/gpt-oss-20b`, fallbacks `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`) | ₹0 | No |
| Text-to-Speech (Default) | Browser Web Speech Synthesis API | ₹0 | No |
| Text-to-Speech (Optional) | Sarvam AI Bulbul (`bulbul:v3` — free signup credits, auto-fallback) | ₹0 | No |
| VAD | Silero VAD (`@ricky0123/vad-web`) + Energy VAD Fallback | ₹0 | No |
| **Total Expenditure** | **Strictly Zero-Cost** | **₹0** | **No** |

- **Remaining API Quotas:** Groq API key verified live against `whisper-large-v3-turbo`, `openai/gpt-oss-20b`, and `qwen/qwen3.8-27b` fallback. Check exact live remaining daily quotas at `https://console.groq.com/settings/limits`.
- **Deployment Status:** Deployment-ready (`backend/Dockerfile`, `render.yaml`, `frontend/vercel.json`, `backend/migrations/001_initial_schema.sql`, `.env.example`), **not yet publicly deployed** (awaiting Supabase/Render/Vercel dashboard setup and GitHub push).

---

## 3. Architecture Summary

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Radix/shadcn-style UI, Lucide icons, Recharts.
- **Voice Layer (Browser):** Echo-cancelled `getUserMedia`, Silero VAD (`@ricky0123/vad-web`) with noise-gated Web Audio fallback, 16 kHz mono WAV encoder, sentence-level TTS playback queue with instant barge-in cancellation, and real EOS → first-audio `onstart` latency measurement.
- **Backend:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, httpx, WebSockets (`/ws/voice`).
- **Database:** SQLite for zero-setup local dev; Supabase PostgreSQL (`001_initial_schema.sql`) for production.
- **Security & Isolation:** HMAC-SHA256 signed `X-Workspace-Id` / `X-Workspace-Token` headers isolate demo workspaces without requiring evaluator login. Phone verification digits are redacted from persisted transcripts, tool logs, and summaries. Custom manager instructions are sanitized against policy overrides and prompt injection.

---

## 4. Implementation Status

### Implemented Features
- [x] Continuous hands-free voice call architecture (`Start Call` / `End Call`, WebSocket `/ws/voice`, Silero VAD + RMS fallback)
- [x] Live states (`Ready`, `Connecting`, `Listening`, `Thinking`, `Speaking`, `Ended`, `Attention Needed`)
- [x] Real audio-amplitude waveform, call timer, mic/speaker indicators, keyboard text fallback
- [x] English, Hindi (Devanagari), and Hinglish detection, switching, and spoken order/digit normalization
- [x] Barge-in speech cancellation with echo grace window + stale backend turn cancellation
- [x] Configurable single silence check-in followed by polite auto-termination
- [x] Real EOS → first audible AI output latency reporting (zero fabricated latency)
- [x] Manager Voice Control Panel: Speed (`0.7x–1.3x`), Tone (`Friendly`, `Formal`, `Empathetic`), Voice Selection + Preview, Language, Reply Length (`Short` / `Detailed`), untrusted Custom Instructions, Reset to Default, DB persistence across refreshes
- [x] Authoritative Aura Skincare policies (shipping ₹499/₹50/3–5 days, returns 7 days unopened/unused/packaging, damage 48h + photos + replacement + handoff, cancellation Processing-only + refuse at door, COD ≤ ₹2,500, custom-only discounts, medical → doctor, unknown → human support, off-topic redirect)
- [x] Exact 6 seeded fictional orders (`ORD-101` to `ORD-106`) with relative delivery times + Evaluator Test Helper + Reset Demo Data with confirmation dialog
- [x] 3 real server-side tools: `get_order_details`, atomic confirmed `cancel_order`, simulated `transfer_to_human` with handoff card
- [x] Persistent redacted Call History with search, intent/resolution/date filtering, detail drawer, and JSON export
- [x] Option A Manager Dashboard computed strictly from real DB records (KPIs, Line/Bar/Pie charts, language breakdown, follow-up table, proper empty state)
- [x] Cost protection (rate limiter, 10-min max call duration, 5 MB audio cap, trimmed history window, 3-model Groq fallback chain)
- [x] Complete documentation (`README.md`, `DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/TESTING.md`, `docs/DEPLOYMENT.md`, `docs/FREE_TIER_GUIDE.md`, `docs/INTERVIEW_GUIDE.md`)

### Not Yet Executed / Pending Credentials
- [ ] Live human microphone/speaker QA in Chrome (barge-in feel, Hindi/Hinglish voice quality, audible `0.75x` vs `1.25x` difference)
- [ ] Public deployment to Supabase + Render Free + Vercel Hobby + public GitHub push
- [ ] Review and personalize `DECISIONS.md` in your own words

---

## 5. Real Verification Results

| Check | Command | Actual Result |
|---|---|---|
| Backend automated tests | `backend/.venv/Scripts/python.exe -m pytest -v` | **22 passed, 1 warning in 0.57s** |
| Frontend TypeScript check | `cd frontend && npm run lint` | **Passed (0 errors)** |
| Frontend production build | `cd frontend && npm run build` | **Passed (`vite build` succeeded in 8.18s)** |
| Playwright E2E UI smoke test | `scratch/e2e_smoke.py` (live FastAPI + Vite dev server) | **Passed (0 page errors; all 5 views verified; Voice Settings persisted across reload; Policy Guardrail triggered)** |
| Live Groq LLM latency benchmark | `python -m tests.benchmark_latency` (`openai/gpt-oss-20b`) | **5/5 samples passed — Median: `644.5 ms`, P95: `728.8 ms`, Min/Max: `613.2 ms` / `728.8 ms`** *(LLM turn latency only; full mic EOS→browser TTS first-audio latency must be recorded from a live Chrome mic call)* |
| Live Groq Whisper STT check | `GroqSTTService.transcribe()` (`whisper-large-v3-turbo`) | **Passed (live HTTP 200 OK)** |
| Live Groq E2E policy & tool tests | `scratch/live_groq_verify.py` + `scratch/live_groq_batch2.py` | **11/11 scenarios passed** (`ORD-101` verify, wrong-digit block, `ORD-103` two-step atomic cancel, `ORD-105` shipped refusal, `ORD-102` 14d return refusal, `ORD-104` 3d packaging check, `ORD-106` damaged handoff, prompt injection blocked, off-topic redirect, unknown policy handoff, Hindi Formal + Hinglish Empathetic live switch; automatic `gpt-oss-20b` → `qwen3.8-27b` fallback verified live on 429 TPM spike) |

*Visual note:* Live Playwright verification recorded 2 offline Google Fonts `ERR_NAME_NOT_RESOLVED` console errors because the verification sandbox has no outbound internet access; zero application JS or API errors occurred.

*Real bug caught & fixed during live Groq testing:* When a primary Groq model returned a `429` TPM spike on round 2 (immediately *after* `cancel_order` had already succeeded in round 1), the fallback model originally restarted from `working_messages` and re-invoked `cancel_order`. Moving `convo` and `completed_rounds` outside the model loop in `backend/app/voice/llm_service.py` (and preserving `cancellation_outcome="CANCELLED"` in `backend/app/tools/executor.py`) resolved the issue cleanly and was re-verified live.

---

## 6. Known Limitations & Honest Notes

1. **Live mic EOS→audio timing pending human Chrome call:** Groq LLM backend latency is verified (`644.5 ms` median / `728.8 ms` P95 on 5 samples) and Groq Whisper STT connectivity is verified, while full end-to-end spoken mic→Whisper→LLM→Chrome SpeechSynthesis timing must be recorded by speaking into Chrome.
2. **Browser TTS voice variation:** Available Hindi/English voices vary by OS/Chrome device. Optional Sarvam AI free signup credits provide higher-quality Indian prosody when `SARVAM_API_KEY` is added.
3. **Render Free cold start:** Service sleeps after 15 minutes of inactivity (~30–60s wake-up), handled gracefully by the frontend waking banner.
4. **Groq Free-Tier limits:** ~10 RPM / ~100 RPD per model limits simultaneous evaluation volume (~12–16 full voice calls/day on Whisper free tier).
5. **Demo security boundary:** Six fictional orders use last 4 phone digits for demo verification; real production requires OTP/authenticated customer sessions and manager RBAC.
6. **Simulated handoff:** Human handoff creates a transparent simulated handoff card; no real human agent is contacted.

---

## 7. Ready-to-Send Submission Email Paragraph (2–3 Factual Sentences)

> I have built **Aria**, a real-time multilingual (English, Hindi, and Hinglish) AI voice customer support agent for **Aura Skincare** on a strictly zero-cost stack using React/TypeScript/Vite, Silero VAD, FastAPI WebSockets, Groq Whisper STT, Groq tool-calling LLMs (`openai/gpt-oss-20b` with fallback chain), browser SpeechSynthesis TTS (with optional Sarvam AI adapter), and SQLite/Supabase PostgreSQL. Authoritative brand policies, two-step confirmed order cancellations, phone-digit redaction, prompt-injection sanitization for custom instructions, and HMAC-isolated demo workspaces are enforced deterministically on the backend. As the selected additional feature (**Option A — Manager Dashboard**), I implemented a database-backed analytics dashboard displaying real call KPIs, response latency, call volume, customer intents, resolution breakdown, language mix, and follow-up tracking.

---

## 8. Submission Readiness Checklist

- [x] Complete working full-stack codebase (no single-file mockup, no fake controls)
- [x] Zero-cost architecture (₹0 expenditure, no credit card required)
- [x] All 6 exact sample orders seeded & Reset Demo Data implemented
- [x] Automated pytest suite passing (22/22)
- [x] Frontend TypeScript check & production build passing
- [x] No secrets or `.env` files committed to Git
- [x] `README.md`, `DECISIONS.md`, `.env.example`, and all `docs/` guides created
- [x] Groq LLM & Whisper STT verified live with real benchmark (`644.5 ms` median / `728.8 ms` P95) and 11/11 live scenario tests
- [ ] Run one live mic + speaker call in Chrome to verify audible speed/tone/barge-in/Hindi/Hinglish and capture full EOS→audio latency
- [ ] Deploy Supabase + Render Free + Vercel Hobby and paste final public URLs above
- [ ] Push to public GitHub repo and paste repo URL + LinkedIn URL above
