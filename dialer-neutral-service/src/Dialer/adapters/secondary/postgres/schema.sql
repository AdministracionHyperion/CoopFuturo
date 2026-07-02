-- Dialer_Old database schema

CREATE TABLE IF NOT EXISTS campaigns (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL,
    agent_id        VARCHAR(100) NOT NULL,
    status          VARCHAR(20) DEFAULT 'draft',
    target_calls    INTEGER DEFAULT 0,
    calls_launched  INTEGER DEFAULT 0,
    calls_answered  INTEGER DEFAULT 0,
    calls_failed    INTEGER DEFAULT 0,
    config          JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS contacts (
    id              BIGSERIAL PRIMARY KEY,
    campaign_id     UUID REFERENCES campaigns(id) ON DELETE CASCADE,
    phone           VARCHAR(20) NOT NULL,
    phone_e164      VARCHAR(20) NOT NULL,
    first_name      VARCHAR(100),
    last_name       VARCHAR(100),
    timezone        VARCHAR(50),
    state           VARCHAR(2),
    dynamic_vars    JSONB DEFAULT '{}',
    status          VARCHAR(20) DEFAULT 'pending',
    attempts        SMALLINT DEFAULT 0,
    last_attempt_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contacts_campaign_status ON contacts (campaign_id, status, last_attempt_at);
CREATE INDEX IF NOT EXISTS idx_contacts_phone ON contacts (phone_e164);

CREATE TABLE IF NOT EXISTS calls (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id     UUID REFERENCES campaigns(id),
    contact_id      BIGINT,
    phone_to        VARCHAR(20) NOT NULL,
    ddi_number_id   VARCHAR(100),
    ddi_number      VARCHAR(20),
    agent_id        VARCHAR(100),
    conversation_id VARCHAR(100) UNIQUE,
    sip_call_id     VARCHAR(100),
    status          VARCHAR(30) DEFAULT 'initiated',
    duration_sec    REAL,
    initiated_at    TIMESTAMPTZ DEFAULT NOW(),
    answered_at     TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    audio_gcs_url   TEXT,
    transcript_gcs_url TEXT,
    transcript_summary TEXT,
    outcome_data    JSONB DEFAULT '{}',
    error_msg       TEXT,
    compliance_check JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_calls_campaign_status ON calls (campaign_id, status);
CREATE INDEX IF NOT EXISTS idx_calls_conversation ON calls (conversation_id);
CREATE INDEX IF NOT EXISTS idx_calls_initiated ON calls (initiated_at DESC);
CREATE INDEX IF NOT EXISTS idx_calls_ddi ON calls (ddi_number_id);

CREATE TABLE IF NOT EXISTS ddis (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    elevenlabs_id   VARCHAR(100) UNIQUE NOT NULL,
    phone_number    VARCHAR(20) NOT NULL,
    label           VARCHAR(100),
    provider        VARCHAR(50) DEFAULT 'telyaco',
    agent_id        VARCHAR(100),
    status          VARCHAR(20) DEFAULT 'active',
    calls_today     INTEGER DEFAULT 0,
    calls_total     BIGINT DEFAULT 0,
    last_used_at    TIMESTAMPTZ,
    registered_at   TIMESTAMPTZ DEFAULT NOW(),
    sip_config      JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_ddis_status ON ddis (status, calls_today);
CREATE INDEX IF NOT EXISTS idx_ddis_elevenlabs ON ddis (elevenlabs_id);

CREATE TABLE IF NOT EXISTS call_ml_features (
    id              BIGSERIAL PRIMARY KEY,
    slot_hour       SMALLINT NOT NULL,
    slot_day        SMALLINT NOT NULL,
    slot_month      SMALLINT NOT NULL,
    calls_total     INTEGER DEFAULT 0,
    calls_answered  INTEGER DEFAULT 0,
    calls_voicemail INTEGER DEFAULT 0,
    calls_no_answer INTEGER DEFAULT 0,
    avg_duration_sec REAL,
    contact_rate    REAL GENERATED ALWAYS AS (
        CASE WHEN calls_total > 0
             THEN calls_answered::real / calls_total::real
             ELSE 0 END
    ) STORED,
    recorded_at     TIMESTAMPTZ DEFAULT NOW(),
    campaign_id     UUID
);

CREATE INDEX IF NOT EXISTS idx_ml_features_slot ON call_ml_features(slot_hour, slot_day);
CREATE INDEX IF NOT EXISTS idx_ml_features_recorded ON call_ml_features(recorded_at DESC);

CREATE MATERIALIZED VIEW IF NOT EXISTS campaign_stats AS
SELECT
    c.id,
    c.name,
    c.status,
    COUNT(ca.id) as total_calls,
    COUNT(ca.id) FILTER (WHERE ca.status = 'answered') as answered,
    COUNT(ca.id) FILTER (WHERE ca.status = 'voicemail') as voicemail,
    COUNT(ca.id) FILTER (WHERE ca.status = 'failed') as failed,
    ROUND(AVG(ca.duration_sec)::numeric, 1) as avg_duration,
    ROUND((COUNT(ca.id) FILTER (WHERE ca.status = 'answered')::float /
           NULLIF(COUNT(ca.id), 0) * 100)::numeric, 2) as contact_rate_pct,
    MAX(ca.initiated_at) as last_call_at
FROM campaigns c
LEFT JOIN calls ca ON ca.campaign_id = c.id
GROUP BY c.id, c.name, c.status;

CREATE UNIQUE INDEX IF NOT EXISTS idx_campaign_stats_id ON campaign_stats(id);

-- === RETRY SCHEDULE (reintentos inteligentes) ===
CREATE TABLE IF NOT EXISTS contact_retry_schedule (
    id              BIGSERIAL PRIMARY KEY,
    contact_id      BIGINT,
    phone_e164      VARCHAR(20) NOT NULL,
    campaign_id     UUID,
    agent_id        VARCHAR(100),
    attempt         SMALLINT DEFAULT 1,
    scheduled_at    TIMESTAMPTZ NOT NULL,
    status          VARCHAR(20) DEFAULT 'pending',
    ddi_number_id   VARCHAR(100),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    executed_at     TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_retry_scheduled ON contact_retry_schedule (scheduled_at, status);
CREATE INDEX IF NOT EXISTS idx_retry_phone ON contact_retry_schedule (phone_e164, campaign_id);

-- === DEAD LETTER QUEUE (llamadas fallidas definitivamente) ===
CREATE TABLE IF NOT EXISTS dead_letter_queue (
    id              BIGSERIAL PRIMARY KEY,
    call_id         VARCHAR(100),
    reason          TEXT NOT NULL,
    phone           VARCHAR(20),
    campaign_id     UUID,
    attempts        SMALLINT DEFAULT 0,
    metadata        JSONB DEFAULT '{}',
    failed_at       TIMESTAMPTZ DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ,
    resolved_by     VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_dlq_failed ON dead_letter_queue (failed_at DESC);

CREATE OR REPLACE FUNCTION reset_ddi_daily_counters()
RETURNS void AS $$
BEGIN
    UPDATE ddis SET calls_today = 0 WHERE calls_today > 0;
END;
$$ LANGUAGE plpgsql;

-- ---------------------------------------------------------------------------
-- Demo endpoint audit log (/api/demo/call).
--
-- One row per request hitting the public demo endpoint. Phone number is
-- stored as SHA-256 (never cleartext) to respect the privacy expectation
-- of a "try it" form visitor. API keys are also hashed.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS demo_calls_audit (
    id              BIGSERIAL PRIMARY KEY,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    client_ip       INET NOT NULL,
    user_agent      TEXT,
    phone_sha256    CHAR(64) NOT NULL,
    api_key_hash    CHAR(64) NOT NULL,
    consent         BOOLEAN NOT NULL,
    status          VARCHAR(20) NOT NULL, -- initiated|rejected|rate_limited|provider_error
    reject_reason   TEXT,
    conversation_id VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_demo_audit_ip_time ON demo_calls_audit (client_ip, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_demo_audit_time ON demo_calls_audit (created_at DESC);

CREATE TABLE IF NOT EXISTS provider_webhook_events (
    id                          BIGSERIAL PRIMARY KEY,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_id_hash               CHAR(64) NOT NULL UNIQUE,
    idempotency_key_hash        CHAR(64) NOT NULL UNIQUE,
    request_hash                CHAR(64) NOT NULL,
    event_type                  VARCHAR(80) NOT NULL,
    provider_status_class       VARCHAR(80),
    call_status                 VARCHAR(80),
    failure_reason_class        VARCHAR(120),
    timestamp_received          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    provider_timestamp          TEXT,
    agent_ref_present           BOOLEAN NOT NULL DEFAULT FALSE,
    phone_ref_present           BOOLEAN NOT NULL DEFAULT FALSE,
    conversation_ref_present    BOOLEAN NOT NULL DEFAULT FALSE,
    sanitized_payload_version   VARCHAR(80) NOT NULL,
    replay_status               VARCHAR(40) NOT NULL,
    idempotency_status          VARCHAR(40) NOT NULL,
    processing_status           VARCHAR(40) NOT NULL,
    error_class                 VARCHAR(120),
    sanitized_metadata          JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_provider_webhook_events_created
    ON provider_webhook_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_provider_webhook_events_type
    ON provider_webhook_events (event_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_provider_webhook_events_processing
    ON provider_webhook_events (processing_status, created_at DESC);

CREATE TABLE IF NOT EXISTS provider_webhook_idempotency (
    id                      BIGSERIAL PRIMARY KEY,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    idempotency_key_hash    CHAR(64) NOT NULL UNIQUE,
    event_id_hash           CHAR(64) NOT NULL,
    request_hash            CHAR(64) NOT NULL,
    status                  VARCHAR(40) NOT NULL,
    response_json           JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_provider_webhook_idempotency_event
    ON provider_webhook_idempotency (event_id_hash);

CREATE TABLE IF NOT EXISTS provider_webhook_event_audit (
    id                      BIGSERIAL PRIMARY KEY,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_id_hash           CHAR(64) NOT NULL,
    idempotency_key_hash    CHAR(64) NOT NULL,
    action                  VARCHAR(80) NOT NULL,
    status                  VARCHAR(40) NOT NULL,
    error_class             VARCHAR(120),
    audit_metadata          JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_provider_webhook_event_audit_created
    ON provider_webhook_event_audit (created_at DESC);
