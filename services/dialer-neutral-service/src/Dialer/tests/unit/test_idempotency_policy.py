from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from core.domain.idempotency import (
    InMemoryIdempotencyStore,
    IdempotencyConflictError,
    IdempotencyKey,
    IdempotencyPolicy,
    IdempotencyRecord,
    IdempotencyStatus,
    InvalidIdempotencyKeyError,
    canonicalize_internal_hyperion_request,
    compute_request_hash,
)


class _FakeStore:
    def __init__(self) -> None:
        self.records: dict[tuple[str, str], IdempotencyRecord] = {}

    async def claim_key(
        self,
        *,
        idempotency_key: str,
        scope: str,
        request_hash: str,
        expires_at: datetime,
    ) -> IdempotencyRecord:
        key = (scope, idempotency_key)
        if key in self.records:
            return self.records[key]
        now = datetime.now(timezone.utc)
        record = IdempotencyRecord(
            id=str(uuid4()),
            idempotency_key=idempotency_key,
            scope=scope,
            status=IdempotencyStatus.CLAIMED,
            request_hash=request_hash,
            response_json=None,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        self.records[key] = record
        return record

    async def find_existing(
        self,
        *,
        scope: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:
        return self.records.get((scope, idempotency_key))


@pytest.mark.parametrize("key", ["hyperion-key-001", "tenant.alpha:dryrun_123"])
def test_valid_idempotency_key_accepted(key: str) -> None:
    assert IdempotencyKey.validate(key) == key


def test_empty_idempotency_key_rejected() -> None:
    with pytest.raises(InvalidIdempotencyKeyError):
        IdempotencyKey.validate("")


@pytest.mark.parametrize("key", ["user@example.com", "phone-1234567890"])
def test_pii_looking_idempotency_key_rejected(key: str) -> None:
    with pytest.raises(InvalidIdempotencyKeyError):
        IdempotencyKey.validate(key)


def test_internal_hyperion_request_hash_is_stable_for_key_order() -> None:
    first = {
        "tenant_id": "tenant_sanitized",
        "source": "hyperion",
        "safe_contact_ref": "contact_ref_001",
        "consent": {"granted": True},
        "metadata": {"case_ref": "case_ref_001", "priority": "low"},
    }
    second = {
        "metadata": {"priority": "low", "case_ref": "case_ref_001"},
        "consent": {"granted": True},
        "safe_contact_ref": "contact_ref_001",
        "source": "hyperion",
        "tenant_id": "tenant_sanitized",
    }

    assert compute_request_hash(first) == compute_request_hash(second)


def test_internal_hyperion_request_hash_changes_for_business_payload() -> None:
    first = {"safe_contact_ref": "contact_ref_001"}
    second = {"safe_contact_ref": "contact_ref_002"}

    assert compute_request_hash(first) != compute_request_hash(second)


def test_internal_hyperion_request_hash_excludes_transport_fields() -> None:
    first = {
        "safe_contact_ref": "contact_ref_001",
        "idempotency_key": "hyperion-key-001",
        "metadata": {
            "correlation_id": "corr-a",
            "request_timestamp": "2026-06-27T00:00:00Z",
        },
    }
    second = {
        "safe_contact_ref": "contact_ref_001",
        "idempotency_key": "hyperion-key-002",
        "metadata": {
            "correlation_id": "corr-b",
            "request_timestamp": "2026-06-27T00:01:00Z",
        },
    }

    assert compute_request_hash(first) == compute_request_hash(second)


def test_canonicalized_request_does_not_carry_idempotency_key() -> None:
    canonical = canonicalize_internal_hyperion_request(
        {
            "safe_contact_ref": "contact_ref_001",
            "idempotency_key": "hyperion-key-001",
        }
    )

    assert "idempotency_key" not in canonical
    assert "hyperion-key-001" not in str(canonical)


@pytest.mark.asyncio
async def test_duplicate_key_same_request_returns_existing_record() -> None:
    policy = IdempotencyPolicy()
    store = _FakeStore()
    payload: dict[str, Any] = {"safe_contact_ref": "contact_ref_001"}

    first = await policy.claim_key(
        store,
        idempotency_key="hyperion-key-001",
        scope="tenant:hyperion:dry-run",
        request_payload=payload,
    )
    second = await policy.claim_key(
        store,
        idempotency_key="hyperion-key-001",
        scope="tenant:hyperion:dry-run",
        request_payload=dict(payload),
    )

    assert second.id == first.id
    assert second.request_hash == first.request_hash


@pytest.mark.asyncio
async def test_duplicate_key_different_request_rejected() -> None:
    policy = IdempotencyPolicy()
    store = _FakeStore()
    await policy.claim_key(
        store,
        idempotency_key="hyperion-key-002",
        scope="tenant:hyperion:dry-run",
        request_payload={"safe_contact_ref": "contact_ref_001"},
    )

    with pytest.raises(IdempotencyConflictError):
        await policy.claim_key(
            store,
            idempotency_key="hyperion-key-002",
            scope="tenant:hyperion:dry-run",
            request_payload={"safe_contact_ref": "contact_ref_002"},
        )


@pytest.mark.asyncio
async def test_in_memory_store_completes_and_replays_response() -> None:
    policy = IdempotencyPolicy()
    store = InMemoryIdempotencyStore()
    payload = {"safe_contact_ref": "contact_ref_001"}

    claimed = await policy.claim_key(
        store,
        idempotency_key="hyperion-key-003",
        scope="tenant:hyperion:dry-run",
        request_payload=payload,
    )
    completed = await store.mark_completed(
        scope=claimed.scope,
        idempotency_key=claimed.idempotency_key,
        response_json={"status": "dry_run_accepted"},
    )
    replay = await policy.claim_key(
        store,
        idempotency_key="hyperion-key-003",
        scope="tenant:hyperion:dry-run",
        request_payload=dict(payload),
    )

    assert replay.id == completed.id
    assert replay.status == IdempotencyStatus.COMPLETED
    assert replay.response_json == {"status": "dry_run_accepted"}


@pytest.mark.asyncio
async def test_in_memory_store_allows_new_claim_after_expiry() -> None:
    policy = IdempotencyPolicy()
    store = InMemoryIdempotencyStore()
    past = datetime(2000, 1, 1, tzinfo=timezone.utc)
    await store.claim_key(
        idempotency_key="hyperion-key-004",
        scope="tenant:hyperion:dry-run",
        request_hash=policy.request_hash({"safe_contact_ref": "old"}),
        expires_at=past,
    )

    claimed = await policy.claim_key(
        store,
        idempotency_key="hyperion-key-004",
        scope="tenant:hyperion:dry-run",
        request_payload={"safe_contact_ref": "new"},
    )

    assert claimed.request_hash == policy.request_hash({"safe_contact_ref": "new"})
    assert claimed.status == IdempotencyStatus.CLAIMED


def test_postgres_migration_sql_exists_and_has_no_secret_contract_values() -> None:
    root = Path(__file__).resolve().parents[4]
    sql_path = root / "docs" / "migrations" / "001_idempotency_keys.sql"
    sql = sql_path.read_text(encoding="utf-8")

    assert "dialer_idempotency_keys" in sql
    assert "UNIQUE (scope, idempotency_key)" in sql
    assert "AUTH_JWT_SECRET" not in sql
    assert "ELEVENLABS_API_KEY" not in sql


def test_provider_webhook_event_migration_is_metadata_only() -> None:
    root = Path(__file__).resolve().parents[4]
    sql_path = root / "docs" / "migrations" / "002_provider_webhook_events.sql"
    sql = sql_path.read_text(encoding="utf-8")
    executable_sql = "\n".join(
        line for line in sql.splitlines() if not line.strip().startswith("--")
    ).lower()

    assert "provider_webhook_events" in executable_sql
    assert "provider_webhook_idempotency" in executable_sql
    assert "provider_webhook_event_audit" in executable_sql
    for forbidden_column in (
        "raw_payload",
        "transcript",
        "audio_url",
        "audio",
        "phone_number",
        "ddi_number",
        "agent_id",
        "phone_number_id",
        "api_key",
        "sip_password",
        "webhook_secret",
    ):
        assert forbidden_column not in executable_sql
