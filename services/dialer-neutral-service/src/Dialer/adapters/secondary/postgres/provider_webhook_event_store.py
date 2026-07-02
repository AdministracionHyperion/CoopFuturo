"""PostgreSQL store for metadata-only provider webhook events."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import asyncpg

from core.domain.idempotency.request_hash import compute_request_hash
from core.domain.post_call.provider_webhook_events import (
    ProviderWebhookEvent,
    ProviderWebhookEventAuditRecord,
    ProviderWebhookEventStatus,
    ProviderWebhookEventStoreResult,
    build_provider_webhook_event,
    safe_hash,
)


class PostgresProviderWebhookEventStore:
    """Persist sanitized provider webhook metadata without raw payloads."""

    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def record_event(
        self,
        *,
        event_id: str,
        idempotency_key: str,
        event_type: str,
        request_payload: dict[str, Any],
        response: dict[str, Any],
        sanitized: dict[str, Any],
    ) -> ProviderWebhookEventStoreResult:
        event_id_hash = safe_hash(event_id)
        idempotency_key_hash = safe_hash(idempotency_key)
        request_hash = compute_request_hash(request_payload)

        async with self._pool.acquire() as conn:
            async with conn.transaction():
                existing_idempotency = await conn.fetchrow(
                    """
                    SELECT request_hash, response_json
                      FROM provider_webhook_idempotency
                     WHERE idempotency_key_hash = $1
                    """,
                    idempotency_key_hash,
                )
                if existing_idempotency:
                    if existing_idempotency["request_hash"] != request_hash:
                        await self._insert_audit(
                            conn,
                            event_id_hash=event_id_hash,
                            idempotency_key_hash=idempotency_key_hash,
                            action="idempotency_conflict",
                            status=ProviderWebhookEventStatus.IDEMPOTENCY_CONFLICT,
                        )
                        return ProviderWebhookEventStoreResult(
                            accepted=False,
                            replayed=False,
                            conflict=True,
                            reason=ProviderWebhookEventStatus.IDEMPOTENCY_CONFLICT.value,
                            audit_record_created=True,
                        )
                    await self._insert_audit(
                        conn,
                        event_id_hash=event_id_hash,
                        idempotency_key_hash=idempotency_key_hash,
                        action="idempotency_replay",
                        status=ProviderWebhookEventStatus.REPLAYED,
                    )
                    return ProviderWebhookEventStoreResult(
                        accepted=True,
                        replayed=True,
                        conflict=False,
                        reason="idempotency_replay",
                        response=_decode_json(existing_idempotency["response_json"]),
                        audit_record_created=True,
                    )

                existing_event = await conn.fetchrow(
                    """
                    SELECT *
                      FROM provider_webhook_events
                     WHERE event_id_hash = $1
                    """,
                    event_id_hash,
                )
                if existing_event:
                    await self._insert_audit(
                        conn,
                        event_id_hash=event_id_hash,
                        idempotency_key_hash=idempotency_key_hash,
                        action="replayed_event_id",
                        status=ProviderWebhookEventStatus.REPLAY_CONFLICT,
                    )
                    return ProviderWebhookEventStoreResult(
                        accepted=False,
                        replayed=False,
                        conflict=True,
                        reason=ProviderWebhookEventStatus.REPLAY_CONFLICT.value,
                        event=_row_to_event(dict(existing_event)),
                        audit_record_created=True,
                    )

                event = build_provider_webhook_event(
                    event_id=event_id,
                    idempotency_key=idempotency_key,
                    event_type=event_type,
                    request_payload=request_payload,
                    sanitized=sanitized,
                    request_hash=request_hash,
                )
                event_row = await conn.fetchrow(
                    """
                    INSERT INTO provider_webhook_events (
                        event_id_hash,
                        idempotency_key_hash,
                        request_hash,
                        event_type,
                        provider_status_class,
                        call_status,
                        failure_reason_class,
                        timestamp_received,
                        provider_timestamp,
                        agent_ref_present,
                        phone_ref_present,
                        conversation_ref_present,
                        sanitized_payload_version,
                        replay_status,
                        idempotency_status,
                        processing_status,
                        error_class,
                        sanitized_metadata
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9,
                        $10, $11, $12, $13, $14, $15, $16, $17, $18::jsonb
                    )
                    RETURNING *
                    """,
                    event.event_id_hash,
                    event.idempotency_key_hash,
                    event.request_hash,
                    event.event_type,
                    event.provider_status_class,
                    event.call_status,
                    event.failure_reason_class,
                    event.timestamp_received,
                    event.provider_timestamp,
                    event.agent_ref_present,
                    event.phone_ref_present,
                    event.conversation_ref_present,
                    event.sanitized_payload_version,
                    event.replay_status,
                    event.idempotency_status,
                    event.processing_status,
                    event.error_class,
                    json.dumps(event.sanitized_metadata, sort_keys=True, default=str),
                )
                await conn.execute(
                    """
                    INSERT INTO provider_webhook_idempotency (
                        idempotency_key_hash,
                        event_id_hash,
                        request_hash,
                        status,
                        response_json
                    )
                    VALUES ($1, $2, $3, $4, $5::jsonb)
                    """,
                    event.idempotency_key_hash,
                    event.event_id_hash,
                    event.request_hash,
                    ProviderWebhookEventStatus.ACCEPTED.value,
                    json.dumps(response, sort_keys=True, default=str),
                )
                await self._insert_audit(
                    conn,
                    event_id_hash=event.event_id_hash,
                    idempotency_key_hash=event.idempotency_key_hash,
                    action="accepted",
                    status=ProviderWebhookEventStatus.ACCEPTED,
                )

        return ProviderWebhookEventStoreResult(
            accepted=True,
            replayed=False,
            conflict=False,
            reason="accepted",
            event=_row_to_event(dict(event_row)),
            response=response,
            audit_record_created=True,
        )

    async def _insert_audit(
        self,
        conn: asyncpg.Connection,
        *,
        event_id_hash: str,
        idempotency_key_hash: str,
        action: str,
        status: ProviderWebhookEventStatus,
        error_class: str | None = None,
    ) -> ProviderWebhookEventAuditRecord:
        now = datetime.now(timezone.utc)
        await conn.execute(
            """
            INSERT INTO provider_webhook_event_audit (
                event_id_hash,
                idempotency_key_hash,
                action,
                status,
                error_class,
                created_at,
                audit_metadata
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
            """,
            event_id_hash,
            idempotency_key_hash,
            action,
            status.value,
            error_class,
            now,
            json.dumps(
                {
                    "metadata_only": True,
                    "raw_payload_persisted": False,
                    "transcript_audio_accessed": False,
                },
                sort_keys=True,
            ),
        )
        return ProviderWebhookEventAuditRecord(
            event_id_hash=event_id_hash,
            idempotency_key_hash=idempotency_key_hash,
            action=action,
            status=status.value,
            error_class=error_class,
            created_at=now,
        )


def _row_to_event(row: dict[str, Any]) -> ProviderWebhookEvent:
    return ProviderWebhookEvent(
        event_id_hash=row["event_id_hash"],
        idempotency_key_hash=row["idempotency_key_hash"],
        request_hash=row["request_hash"],
        event_type=row["event_type"],
        provider_status_class=row.get("provider_status_class"),
        call_status=row.get("call_status"),
        failure_reason_class=row.get("failure_reason_class"),
        timestamp_received=row["timestamp_received"],
        provider_timestamp=row.get("provider_timestamp"),
        agent_ref_present=bool(row["agent_ref_present"]),
        phone_ref_present=bool(row["phone_ref_present"]),
        conversation_ref_present=bool(row["conversation_ref_present"]),
        sanitized_payload_version=row["sanitized_payload_version"],
        replay_status=row["replay_status"],
        idempotency_status=row["idempotency_status"],
        processing_status=row["processing_status"],
        error_class=row.get("error_class"),
        sanitized_metadata=_decode_json(row.get("sanitized_metadata")),
    )


def _decode_json(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        decoded = json.loads(value)
        return decoded if isinstance(decoded, dict) else {}
    return dict(value)
