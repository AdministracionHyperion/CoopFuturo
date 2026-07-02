-- Proposed/additive metadata-only provider webhook event storage.
-- This migration intentionally does not define columns for raw provider
-- payloads, transcripts, audio, phone numbers, DDI, raw provider IDs,
-- API keys or SIP credentials.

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
