# Deployment Guide (Strictly ₹0)

This guide deploys **Aria** publicly with zero expenditure and no credit card required using:
- **Database:** Supabase PostgreSQL (Free Tier)
- **Backend:** Render Web Service (Free Docker Tier, HTTPS + WSS included)
- **Frontend:** Vercel (Hobby Free Tier, HTTPS required for Chrome mic access)

---

## Step 1: Supabase PostgreSQL (Free Tier)
1. Sign up at https://supabase.com (no credit card required).
2. Create a new project in a nearby region (e.g., Mumbai `ap-south-1`).
3. Open **SQL Editor** → paste and execute `backend/migrations/001_initial_schema.sql`.
4. Go to **Connect → Session Pooler** (IPv4-compatible for Render Free).
5. Copy the connection URI and convert the prefix to `postgresql+psycopg://` with `?sslmode=require`:
   ```
   postgresql+psycopg://postgres.<ref>:<password>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```

## Step 2: Push Code to GitHub (Public Repo)
```powershell
git remote add origin https://github.com/<your-username>/aria-aura-skincare.git
git push -u origin main
```
*(Double-check `git status` confirms NO `.env`, `.db`, or secret keys are tracked.)*

## Step 3: Render Free Backend (Docker)
1. Sign up at https://render.com with GitHub (no credit card required).
2. Click **New → Web Service** (or **Blueprint** using `render.yaml`).
3. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** Docker
   - **Plan:** Free
   - **Health Check Path:** `/health`
4. Set environment variables:
   - `APP_ENV=production`
   - `ALLOWED_ORIGINS=https://<your-app>.vercel.app`
   - `WORKSPACE_SECRET=<long-random-string>`
   - `DATABASE_URL=<supabase-session-pooler-uri>`
   - `GROQ_API_KEY=<your-free-groq-key>`
   - `GROQ_STT_MODEL=whisper-large-v3-turbo`
   - `GROQ_STT_FALLBACK_MODEL=whisper-large-v3`
   - `GROQ_LLM_MODEL=openai/gpt-oss-20b`
   - `GROQ_LLM_FALLBACK_MODELS=qwen/qwen3.8-27b,openai/gpt-oss-120b`
   - `TTS_PROVIDER=browser`
   - `SARVAM_API_KEY=` *(optional — leave blank for ₹0 browser TTS)*
5. Deploy and verify `https://<your-backend>.onrender.com/health` returns `"status": "ok"`.

## Step 4: Vercel Free Frontend
1. Sign up at https://vercel.com with GitHub (Hobby plan, no credit card).
2. Import the repository and set **Root Directory** to `frontend`.
3. Add environment variables:
   - `VITE_API_BASE_URL=https://<your-backend>.onrender.com`
   - `VITE_WS_BASE_URL=wss://<your-backend>.onrender.com`
4. Deploy! Note the final `https://<your-app>.vercel.app` URL.
5. Go back to Render and verify `ALLOWED_ORIGINS` matches your exact Vercel URL (no trailing slash), then redeploy backend if changed.

## Production Environment Variable Checklist
- [ ] `APP_ENV=production`
- [ ] `ALLOWED_ORIGINS` exact Vercel URL
- [ ] `WORKSPACE_SECRET` randomly generated (not dev default)
- [ ] `DATABASE_URL` Supabase Session Pooler with `sslmode=require`
- [ ] `GROQ_API_KEY` valid free-tier key
- [ ] `VITE_API_BASE_URL` uses `https://`
- [ ] `VITE_WS_BASE_URL` uses `wss://` (required for WebSockets over HTTPS)
