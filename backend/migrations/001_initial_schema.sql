-- Aria — Aura Skincare AI Voice Agent
-- Initial PostgreSQL Schema for Supabase Free Tier
-- Run this in Supabase SQL Editor to create all required tables and indexes.

CREATE TABLE IF NOT EXISTS workspaces (
    id VARCHAR(64) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_active_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    call_counter INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    workspace_id VARCHAR(64) NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    order_id VARCHAR(32) NOT NULL,
    customer_name VARCHAR(120) NOT NULL,
    phone_last_four VARCHAR(4) NOT NULL,
    item_name VARCHAR(200) NOT NULL,
    value_inr INTEGER NOT NULL,
    payment_method VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    courier VARCHAR(80),
    tracking_number VARCHAR(80),
    delivery_notes TEXT,
    days_since_delivery INTEGER,
    hours_since_order INTEGER,
    expected_in_days INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_workspace_order UNIQUE (workspace_id, order_id),
    CONSTRAINT chk_phone_four CHECK (char_length(phone_last_four) = 4),
    CONSTRAINT chk_status CHECK (status IN ('Processing', 'Shipped', 'Out for Delivery', 'Delivered', 'Cancelled'))
);

CREATE INDEX IF NOT EXISTS idx_orders_workspace ON orders(workspace_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(workspace_id, status);

CREATE TABLE IF NOT EXISTS voice_settings (
    workspace_id VARCHAR(64) PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
    speed DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (speed >= 0.7 AND speed <= 1.3),
    tone VARCHAR(32) NOT NULL DEFAULT 'Friendly' CHECK (tone IN ('Friendly', 'Formal', 'Empathetic')),
    voice_id VARCHAR(160) NOT NULL DEFAULT 'browser-auto-primary',
    voice_label VARCHAR(160) NOT NULL DEFAULT 'Auto English/Hindi (Default)',
    language VARCHAR(32) NOT NULL DEFAULT 'Auto-detect' CHECK (language IN ('Auto-detect', 'English', 'Hindi', 'Hinglish')),
    reply_length VARCHAR(32) NOT NULL DEFAULT 'Short' CHECK (reply_length IN ('Short', 'Detailed')),
    custom_instructions TEXT NOT NULL DEFAULT '',
    silence_checkin_seconds INTEGER NOT NULL DEFAULT 12 CHECK (silence_checkin_seconds >= 5 AND silence_checkin_seconds <= 60),
    silence_end_seconds INTEGER NOT NULL DEFAULT 26 CHECK (silence_end_seconds >= 10 AND silence_end_seconds <= 120),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS call_records (
    id SERIAL PRIMARY KEY,
    workspace_id VARCHAR(64) NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    call_id VARCHAR(32) NOT NULL,
    customer_intent VARCHAR(64) NOT NULL DEFAULT 'GENERAL_INQUIRY',
    order_id VARCHAR(32),
    customer_verified BOOLEAN NOT NULL DEFAULT FALSE,
    resolution_status VARCHAR(32) NOT NULL DEFAULT 'NEEDS_FOLLOW_UP',
    tools_used JSONB NOT NULL DEFAULT '[]'::jsonb,
    handed_off_to_human BOOLEAN NOT NULL DEFAULT FALSE,
    language VARCHAR(32) NOT NULL DEFAULT 'English',
    customer_sentiment VARCHAR(32) NOT NULL DEFAULT 'NEUTRAL',
    voice_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    initial_voice_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    settings_changes JSONB NOT NULL DEFAULT '[]'::jsonb,
    call_summary TEXT NOT NULL DEFAULT '',
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    avg_latency_ms DOUBLE PRECISION,
    median_latency_ms DOUBLE PRECISION,
    transcript JSONB NOT NULL DEFAULT '[]'::jsonb,
    tool_logs JSONB NOT NULL DEFAULT '[]'::jsonb,
    latencies_ms JSONB NOT NULL DEFAULT '[]'::jsonb,
    verification_outcome VARCHAR(64),
    cancellation_outcome VARCHAR(64),
    handoff_details JSONB,
    ended_reason VARCHAR(64) DEFAULT 'completed',
    CONSTRAINT uq_workspace_call UNIQUE (workspace_id, call_id)
);

CREATE INDEX IF NOT EXISTS idx_calls_workspace_started ON call_records(workspace_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_calls_intent ON call_records(workspace_id, customer_intent);
CREATE INDEX IF NOT EXISTS idx_calls_resolution ON call_records(workspace_id, resolution_status);

-- Note: For the public zero-login demo, backend accesses Supabase using the
-- private DATABASE_URL / service credentials ONLY from the FastAPI server and
-- isolates every row strictly by HMAC-verified workspace_id.
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE call_records ENABLE ROW LEVEL SECURITY;
