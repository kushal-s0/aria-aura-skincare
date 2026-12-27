# Zero-Cost Free-Tier Guide (Total Budget: ₹0)

Every service selected for **Aria** operates on a permanent free tier with **no credit card required** and **no automatic paid upgrades**.

## 1. Free Signup Links & Key Setup

| Service | Signup URL | How to Get Key / Connect | Credit Card? |
|---|---|---|---|
| **Groq Cloud** (STT + LLM) | https://console.groq.com | Dashboard → **API Keys** → Create Key → set `GROQ_API_KEY` | No |
| **Browser Web Speech TTS** | Built into Chrome/Edge | Default zero-cost engine (zero setup required) | No |
| **Sarvam AI** *(Optional)* | https://dashboard.sarvam.ai | Signup gives ₹100 free non-expiring credits → **API Keys** → optional `SARVAM_API_KEY` | No |
| **Supabase** (PostgreSQL) | https://supabase.com | New Free Project → SQL Editor migration → Session Pooler URI | No |
| **Render** (Backend) | https://render.com | Connect GitHub repo → Docker Web Service (`plan: free`) | No |
| **Vercel** (Frontend) | https://vercel.com | Connect GitHub repo → Hobby Plan (`frontend/` root) | No |
| **GitHub** (Repo) | https://github.com | Public repository | No |

## 2. Verified Free-Tier Limits (2026)

- **Groq Whisper (`whisper-large-v3-turbo`):**
  - ~10 RPM, ~100 RPD, ~1,800 audio seconds/hour, ~7,200 audio seconds/day, 25 MB max file size.
- **Groq LLM (`openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`):**
  - ~10 RPM, ~100–1,000 RPD (model-dependent), ~8,000 TPM, ~200,000 TPD per model.
  - Exact live limits: https://console.groq.com/settings/limits
- **Sarvam AI Bulbul *(Optional)*:**
  - ₹100 free universal signup credits (never expire). Bulbul V4 Flash ≈ ₹2 / 1,000 chars (~50,000 chars free). Auto-falls back to Browser TTS if credits run out.
- **Supabase Free PostgreSQL:**
  - 500 MB DB storage, 2 active projects, pauses after 7 days of zero DB activity (restore in dashboard with one click).
- **Render Free Web Service:**
  - 0.1 CPU, 512 MB RAM, 750 instance hours/month, 5 GB bandwidth. Sleeps after 15 minutes of inactivity (~30–60s cold start). Supports `wss://` WebSockets.
- **Vercel Hobby:**
  - 100 GB Fast Data Transfer, automatic HTTPS, custom SPA rewrites.

## 3. Estimated Demo Calls Supported on Free Tier

- Assuming an average call has **6–8 short customer utterances** (~5 seconds audio each = ~35 seconds STT, ~8 LLM turns with trimmed context):
  - **Groq Whisper Free:** ~12–16 full voice calls/day (100 RPD / ~7 turns per call).
  - **Groq LLM Free (with 3-model fallback chain):** ~30–60 full voice calls/day across `gpt-oss-20b` + `qwen3.8-27b` + `gpt-oss-120b`.
  - **Browser TTS:** Unlimited (₹0).
  - **Tip for evaluator day:** Keep test calls focused before sharing the link so daily Groq RPD stays near full capacity!

## 4. Built-In Cost Protection Mechanisms

- In-memory API rate limiter (`RATE_LIMIT_REQUESTS_PER_MINUTE=60`).
- Hard maximum call duration (`MAX_CALL_DURATION_SECONDS=600` = 10 minutes).
- Audio clip safety cap (`WS_MAX_AUDIO_BYTES=5 MB`).
- Context window trimming (`groq_max_history_messages=16`) + concise `max_tokens` (`140` Short / `280` Detailed) to protect free-tier 8K TPM.
- Graceful 429 fallback across 3 Groq LLM models and 2 Whisper models.
- Zero automatic billing or paid API dependencies anywhere in code.

## 5. Known Free-Tier Limitations & How to Avoid Charges

- **Do not** add a credit card to Groq, Render, Vercel, or Supabase.
- **Do not** enable auto-recharge on Sarvam AI (leave `SARVAM_API_KEY` empty if you want 100% browser TTS).
- Note that Render Free sleeps after 15 min idle — warm the backend URL once right before a live interview/demo (without running artificial keep-alive bots).
- Note that Supabase Free pauses after 7 days idle — check your Supabase dashboard the day before evaluation to make sure the project is active.
