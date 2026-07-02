-- Proposed migration only. Do not apply to a real database from this repo.
-- Adds a persistable idempotency contract for future single-call dispatch.

CREATE TABLE IF NOT EXISTS dialer_idempotency_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key TEXT NOT NULL,
    scope TEXT NOT NULL,
    status TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_dialer_idempotency_status
        CHECK (status IN ('claimed', 'completed', 'failed', 'expired')),
    CONSTRAINT uq_dialer_idempotency_scope_key
        UNIQUE (scope, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_dialer_idempotency_expires_at
    ON dialer_idempotency_keys (expires_at);
