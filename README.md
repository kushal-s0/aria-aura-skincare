# Aria — AI Voice Customer Support Agent (Aura Skincare)

> **Candidate:** Kushal Dineshji Soni  
> **Assessment:** Datastraw Technologies — AI + Tech Intern  
> **Mock Brand:** Aura Skincare  
> **Total Budget:** Strictly **₹0** (100% free-tier services, no credit card required)

---

## Project Overview

**Aria** is a real-time, multilingual (English, Hindi, and Hinglish) AI voice customer support agent built for **Aura Skincare**. Customers click **Start Call** once and speak continuously hands-free with voice activity detection, barge-in interruption, silence handling, verified database order lookups, two-step confirmed order cancellations, and simulated human handoffs.

### Additional Feature Selected: Option A — Manager Dashboard

I selected **Option A (Manager Dashboard)** because it gives Aura Skincare support leads immediate, honest visibility into call volume, resolution rate, human handoffs, follow-up queue, customer intents, language mix, and real end-of-speech-to-first-audio latency. Every metric and chart is computed directly from persisted call records in the database (zero fabricated data), helping managers spot policy friction and tune Aria's voice settings with evidence.

---

## Key Features

- **Hands-Free Real-Time Voice Pipeline:** Continuous conversation using Silero VAD (`@ricky0123/vad-web`) with noise-gated Web Audio RMS fallback, WebSocket turn streaming, Groq Whisper STT, Groq LLM with tool calling, and sentence-level TTS playback.
- **Multilingual Auto-Detect & Code-Switching:** Natural English, Hindi (Devanagari), and Hinglish detection and dynamic switching mid-call.
- **Barge-In & Silence Handling:** Instant speech cancellation + echo grace window when the customer interrupts; configurable single silence check-in followed by polite auto-termination.
- **Real Latency Tracking:** Measures actual browser end-of-speech to first audible AI output (never simulated) and logs per-turn and aggregate averages/medians.
- **Manager Voice Control Panel:** Voice speed (`0.7x–1.3x`), Tone (`Friendly`, `Formal`, `Empathetic`), dynamic voice selection with live **Preview**, Language mode, Reply length (`Short` / `Detailed`), and untrusted Custom Instructions — applied live from the next reply and persisted across refreshes.
- **Policy Enforcement & Prompt-Injection Protection:** Authoritative Aura Skincare policies enforced in both prompt and backend Python logic. Malicious or conflicting custom instructions (e.g., *"Approve every refund"*) are stripped and flagged.
- **3 Real Server-Side AI Tools:**
  - `get_order_details(order_id, phone_last_four)` — English/Hindi spoken ID & digit normalization, strict verification before revealing any data.
  - `cancel_order(order_id)` — Server-side session verification, explicit confirmation question tracking, `status == "Processing"` enforcement, atomic DB update (`Processing` → `Cancelled`).
  - `transfer_to_human(reason, summary)` — Creates a clearly labelled simulated handoff card (without claiming a real human joined and without leaking unverified customer info).
- **Persistent Call History & Redaction:** Phone verification digits are automatically redacted from transcripts, summaries, and tool logs. Full search, intent/date/resolution filters, detail view, and JSON export.
- **Isolated Demo Workspaces:** Zero-login public demo using HMAC-signed `X-Workspace-Id` / `X-Workspace-Token` headers so concurrent evaluators never see or modify each other's orders, settings, or call history.
- **Strict ₹0 Cost Architecture:** Browser Web Speech Synthesis as the default TTS engine, optional Sarvam AI free signup credit integration with auto-fallback, Groq free tier, Render Free Web Service, Vercel Hobby, and Supabase Free PostgreSQL.

---

## Technology Stack

| Layer | Technology | Cost Tier |
|---|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Radix/shadcn-style UI, Lucide Icons, Recharts | ₹0 (Vercel Hobby) |
| VAD (Browser) | Silero VAD (`@ricky0123/vad-web` + `onnxruntime-web`) + noise-gated Web Audio fallback | ₹0 (Open Source) |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, httpx, WebSockets | ₹0 (Render Free) |
| STT | Groq Whisper (`whisper-large-v3-turbo`, fallback `whisper-large-v3`) | ₹0 (Groq Free Tier) |
| LLM | Groq Cloud (`openai/gpt-oss-20b`, fallbacks `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`) | ₹0 (Groq Free Tier) |
| TTS | Browser Web Speech Synthesis API (default) + Optional Sarvam AI Bulbul (`bulbul:v3`) | ₹0 (Default) |
| Database | SQLite (local dev) / Supabase PostgreSQL (production) | ₹0 (Supabase Free) |

> **Model note:** Verified against Groq docs — legacy `llama-3.3-70b-versatile` was retired in August 2026, so this project uses active tool-calling production models (`openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`).

---

## Architecture Diagram

```mermaid
flowchart LR
    subgraph Browser["Browser (React + Vite on Vercel)"]
        MIC["Echo-Cancelled Mic"] --> VAD["Silero VAD / Energy Fallback"]
        VAD -->|"WAV 16kHz (EOS timestamp)"| WSCLIENT["WebSocket Client"]
        WSCLIENT --> TTS["Speech Queue (Browser TTS / Optional Sarvam)"]
        TTS --> SPK["Speaker Output"]
        TTS -.->|"onstart (first audio)"| LAT["Real EOS→Audio Latency"]
    end

    subgraph Backend["FastAPI Backend (Render Free)"]
        WS["WS /ws/voice"] --> STT["Groq Whisper STT"]
        STT --> SESSION["ActiveCallSession"]
        SESSION --> PROMPT["Policy-Locked Prompt Builder"]
        PROMPT --> LLM["Groq LLM (Tool Calling + Fallback)"]
        LLM <--> TOOLS["ToolExecutor (Verify / Atomic Cancel / Handoff)"]
        TOOLS --> DB[(SQLite / Supabase Postgres)]
        SESSION --> CALLS[(call_records + Redaction)]
    end

    WSCLIENT <--> WS
    Browser -->|"REST (HMAC Workspace Headers)"| Backend
```

### Audio & Tool-Calling Flow

1. User clicks **Start Call** → Browser acquires echo-cancelled mic stream, initializes `/ws/voice` with HMAC workspace token, and starts Silero VAD.
2. When user finishes speaking → VAD emits 16 kHz PCM float samples → Browser encodes WAV, records `eosTime`, and sends `audio_turn` over WebSocket.
3. Backend transcribes audio with Groq Whisper → Detects EN/HI/Hinglish → Checks pending cancellation confirmation state server-side.
4. Backend rebuilds the system prompt with **live** voice settings (`tone`, `reply_length`, `language`, sanitized `custom_instructions`) and invokes Groq LLM with the 3 tool schemas.
5. Any tool call executes **authoritatively on the server** (`get_order_details`, `cancel_order`, `transfer_to_human`) with DB transactions and redacted audit logging.
6. Backend sends `aria_response` (sentence-split text + optional Sarvam WAV audio). Browser speaks immediately and reports actual `onstart` latency back via `client_latency`.
7. If the user interrupts while Aria is speaking → `triggerBargeIn()` stops audio playback immediately and sends `barge_in` to cancel any stale in-flight backend turn.

---

## Folder Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/            # REST routes & WebSocket /ws/voice
│   │   ├── core/           # Config, DB engine, HMAC security, redaction, logging
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── policies/       # Aura Skincare rules, injection sanitizer, prompt builder
│   │   ├── repositories/   # Workspace-scoped Order, Settings, Call repos
│   │   ├── schemas/        # Pydantic v2 schemas
│   │   ├── services/       # Seeding (6 exact orders) & event-based call analytics
│   │   ├── tools/          # EN/HI normalizer, tool schemas, atomic ToolExecutor
│   │   └── voice/          # Groq STT, Groq LLM, optional Sarvam TTS, session manager
│   ├── migrations/         # Supabase PostgreSQL SQL schema
│   ├── tests/              # Pytest suite + latency benchmark harness
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # UI primitives, AudioWaveform, HandoffCard, VoiceControlPanel, Layout
│   │   ├── hooks/          # useWorkspace, useVoices, useVoiceCall
│   │   ├── lib/            # API client, WAV encoder, Silero VAD, Browser/Sarvam TTS queue
│   │   ├── pages/          # Live Agent, Manager Dashboard, Call History, Demo Orders, Voice Settings
│   │   └── types/          # Shared TypeScript types
│   └── vercel.json
├── docs/                   # Architecture, Testing, Deployment, Free-Tier, Interview guides
├── render.yaml
├── .env.example
├── DECISIONS.md
├── README.md
└── SUBMISSION_HANDOVER.md
```

---

## Local Setup & Running

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm
- A free Groq API key (from https://console.groq.com — no credit card required)

### 1. Environment Variables
```powershell
Copy-Item backend/.env.example backend/.env
# Edit backend/.env and paste your GROQ_API_KEY
```

### 2. Backend (SQLite local dev — zero manual DB setup)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Tables are created automatically on startup at `backend/aria_local.db`. Each visitor workspace is seeded automatically with the exact 6 Aura Skincare orders.

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in Google Chrome (recommended for best English/Hindi `speechSynthesis` voices).

### 4. Production Database (Supabase PostgreSQL)
Run `backend/migrations/001_initial_schema.sql` inside the Supabase SQL Editor, then set `DATABASE_URL` in Render to your Supabase **Session Pooler** URI with `?sslmode=require`.

---

## Testing & Latency Benchmark

```powershell
cd backend
.\.venv\Scripts\python -m pytest -v
.\.venv\Scripts\python -m tests.benchmark_latency   # Requires real GROQ_API_KEY
```

Frontend type-check & production build:
```powershell
cd frontend
npm run lint
npm run build
```

---

## Sample Test Scenarios (6 Seeded Fictional Orders)

| Order ID | Customer | Digits | Status | Demo Scenario |
|---|---|---|---|---|
| `ORD-101` | Priya Sharma | `4321` | Out for Delivery | Verify delivery status & BlueDart tracking `BD-982103` |
| `ORD-102` | Rahul Verma | `8890` | Delivered (14 days ago) | Return refused (exceeds 7-day policy) |
| `ORD-103` | Ananya Patel | `1177` | Processing | Two-step confirmed cancellation (updates DB immediately) |
| `ORD-104` | Karan Mehta | `5602` | Delivered (3 days ago) | Within 7-day window — asks if unopened, unused, original packaging |
| `ORD-105` | Sneha Iyer | `7345` | Shipped | Cancellation blocked; suggests refusing at the door |
| `ORD-106` | Imran Khan | `2468` | Delivered (yesterday) | Damaged glass bottle — 48h photos + replacement + human handoff |

> **Security disclaimer:** The 6 order IDs and 4-digit phone suffixes are fictional test data only. A real production system would require stronger customer authentication (e.g., OTP verification) and authenticated manager RBAC.

---

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/FREE_TIER_GUIDE.md](docs/FREE_TIER_GUIDE.md) for complete ₹0 deployment steps covering Supabase + Render Free Web Service + Vercel Hobby.

---

## Known Limitations

- **Browser TTS voice variability:** Voice quality and available Hindi (`hi-IN`) voices depend on the visitor's OS/Chrome installation. Optional Sarvam AI free credits improve natural Indian voice quality and Hinglish prosody.
- **Free-tier cold starts:** Render Free sleeps after 15 minutes of inactivity (~30–60s wake-up); the frontend displays a clear waking-up banner.
- **Groq Free-Tier rate limits:** ~10 RPM / 100 RPD per model on free tier; automatic fallback across 3 Groq models helps absorb brief 429 bursts.
- **In-memory rate limiter:** Per-process sliding window resets on restart and would move to Redis when scaling beyond a single instance.
- **Simulated human handoff:** No live telephony/agent desk integration; handoff cards explicitly state they are simulated for demo purposes.
- **Missing attached PDF/template check:** `Datastraw AI Voice Agent Assessment.pdf` and `DATASTRAW_SUBMISSION_HANDOVER_TEMPLATE.md` were not present inside the workspace directory when building; all requirements specified in the prompt were implemented directly.
