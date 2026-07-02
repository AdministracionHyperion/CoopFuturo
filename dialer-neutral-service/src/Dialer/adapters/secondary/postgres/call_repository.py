"""PostgreSQL call repository with batch insert buffering and failover."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional

import asyncpg

from core.domain.entities.call import Call
from core.domain.security.redaction import hash_phone
from core.domain.value_objects.call_status import CallStatus
from core.domain.value_objects.phone_number import PhoneNumber
from core.ports.outbound.i_call_repository import ICallRepository

logger = logging.getLogger(__name__)


class CallRepository(ICallRepository):
    def __init__(self, pool: asyncpg.Pool, flush_interval: float = 2.0, batch_size: int = 500):
        self._pool = pool
        self._insert_buffer: list[dict[str, Any]] = []
        self._buffer_lock = asyncio.Lock()
        self._flush_interval = flush_interval
        self._batch_size = batch_size

    async def save(self, call: Call) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO calls (id, campaign_id, contact_id, phone_to,
                   ddi_number_id, ddi_number, agent_id, status, initiated_at,
                   conversation_id, sip_call_id, error_msg, compliance_check)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                   ON CONFLICT (conversation_id) DO NOTHING""",
                call.id, call.campaign_id, call.contact_id,
                str(call.phone_to), call.ddi_number_id, call.ddi_number,
                call.agent_id, call.status.value, call.initiated_at,
                call.conversation_id, call.sip_call_id,
                call.error_msg, str(call.compliance_check),
            )

    async def update(self, call: Call) -> None:
        # UPSERT by ``id`` rather than a plain UPDATE. The dispatcher
        # calls ``buffer_call`` (batched insert) BEFORE the slow
        # ElevenLabs dial, then ``update`` with the real
        # ``conversation_id``. If the batch flusher hasn't persisted
        # the row yet (the default flush interval is 2 s), a plain
        # UPDATE would silently no-op and the row would never appear.
        # Upserting guarantees the call is persisted exactly once and
        # always reflects the latest state, and it cooperates with the
        # buffer flusher below which conflicts on the same ``id``.
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO calls (id, campaign_id, contact_id, phone_to,
                                   ddi_number_id, ddi_number, agent_id,
                                   status, initiated_at, conversation_id,
                                   sip_call_id, duration_sec, answered_at,
                                   completed_at, audio_gcs_url,
                                   transcript_gcs_url, transcript_summary,
                                   error_msg)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,
                        $16,$17,$18)
                ON CONFLICT (id) DO UPDATE SET
                    status             = EXCLUDED.status,
                    ddi_number_id      = EXCLUDED.ddi_number_id,
                    ddi_number         = EXCLUDED.ddi_number,
                    conversation_id    = EXCLUDED.conversation_id,
                    sip_call_id        = EXCLUDED.sip_call_id,
                    duration_sec       = EXCLUDED.duration_sec,
                    answered_at        = EXCLUDED.answered_at,
                    completed_at       = EXCLUDED.completed_at,
                    audio_gcs_url      = EXCLUDED.audio_gcs_url,
                    transcript_gcs_url = EXCLUDED.transcript_gcs_url,
                    transcript_summary = EXCLUDED.transcript_summary,
                    error_msg          = EXCLUDED.error_msg
                """,
                call.id, call.campaign_id, call.contact_id,
                str(call.phone_to), call.ddi_number_id, call.ddi_number,
                call.agent_id, call.status.value, call.initiated_at,
                call.conversation_id, call.sip_call_id,
                call.duration_sec, call.answered_at, call.completed_at,
                call.audio_gcs_url, call.transcript_gcs_url,
                call.transcript_summary, call.error_msg,
            )

    async def get_by_conversation_id(self, conversation_id: str) -> Optional[Call]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM calls WHERE conversation_id=$1", conversation_id
            )
            if not row:
                return None
            return self._row_to_call(dict(row))

    async def buffer_call(self, call: Call) -> None:
        async with self._buffer_lock:
            self._insert_buffer.append(call.to_dict())
            if len(self._insert_buffer) >= self._batch_size:
                await self._flush_buffer()

    async def flush(self) -> None:
        async with self._buffer_lock:
            await self._flush_buffer()

    async def _flush_buffer(self) -> None:
        if not self._insert_buffer:
            return
        batch = self._insert_buffer.copy()
        self._insert_buffer.clear()

        try:
            async with self._pool.acquire() as conn:
                # Conflict on ``id`` (not on ``conversation_id``). When
                # ``buffer_call`` runs the conversation_id is still NULL
                # and Postgres treats NULLs as distinct for UNIQUE
                # constraints, so a conversation_id-based conflict
                # wouldn't fire and we'd end up with duplicate rows or
                # a PK violation. Conflicting on the primary key means
                # the flush becomes a no-op whenever ``update`` already
                # upserted the row, which is the common path.
                #
                # The column list mirrors ``Call.to_dict`` -- every
                # field that's set at ``buffer_call`` time ends up here
                # so that a row landing via the flush path (e.g. a
                # campaign that was stopped before ``update`` could run)
                # still carries ``contact_id``, ``ddi_number``,
                # ``error_msg`` and ``compliance_check``. That keeps
                # downstream audits (DLQ triage, per-contact history)
                # honest regardless of which write path wins.
                await conn.executemany(
                    """INSERT INTO calls
                           (id, campaign_id, contact_id, phone_to,
                            ddi_number_id, ddi_number, agent_id,
                            status, initiated_at, conversation_id,
                            sip_call_id, error_msg, compliance_check)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                       ON CONFLICT (id) DO NOTHING""",
                    [
                        (
                            c["id"], c["campaign_id"],
                            c.get("contact_id"),
                            c["phone_to"],
                            c["ddi_number_id"], c.get("ddi_number"),
                            c["agent_id"], c["status"],
                            c["initiated_at"], c["conversation_id"],
                            c.get("sip_call_id"),
                            c.get("error_msg"),
                            # ``compliance_check`` is a jsonb column;
                            # serialise the dict so asyncpg sends it as
                            # a valid JSON string instead of Python's
                            # ``str(dict)`` which uses single quotes.
                            json.dumps(c.get("compliance_check") or {}),
                        )
                        for c in batch
                    ],
                )
        except Exception:
            logger.exception("Failed to flush call buffer (%d items)", len(batch))
            async with self._buffer_lock:
                self._insert_buffer = batch + self._insert_buffer

    async def mark_completed(
        self,
        conversation_id: str,
        status: str,
        duration_sec: float,
        audio_gcs_url: Optional[str] = None,
        transcript_gcs_url: Optional[str] = None,
        summary: Optional[str] = None,
        outcome_data: Optional[dict[str, Any]] = None,
    ) -> None:
        import json
        async with self._pool.acquire() as conn:
            await conn.execute(
                """UPDATE calls SET
                   status = CASE
                       WHEN $2 = 'no_answer'
                        AND (COALESCE(duration_sec, 0) > 0
                             OR status IN ('answered', 'completed', 'voicemail'))
                       THEN status
                       ELSE $2
                   END,
                   duration_sec = GREATEST(COALESCE(duration_sec, 0), COALESCE($3, 0)),
                   completed_at=NOW(),
                   audio_gcs_url=COALESCE($4, audio_gcs_url),
                   transcript_gcs_url=COALESCE($5, transcript_gcs_url),
                   transcript_summary=COALESCE($6, transcript_summary),
                   outcome_data=COALESCE(outcome_data, '{}'::jsonb) || $7::jsonb
                   WHERE conversation_id=$1""",
                conversation_id, status, duration_sec,
                audio_gcs_url, transcript_gcs_url, summary,
                json.dumps(outcome_data or {}),
            )

    async def mark_compliance_skip(self, contact: Any) -> None:
        """Registra un contacto que fue omitido por compliance."""
        phone = getattr(contact, "phone_e164", None) or getattr(contact, "phone", "")
        campaign_id = getattr(contact, "campaign_id", None)
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO calls (id, campaign_id, phone_to, status,
                       initiated_at, compliance_check)
                       VALUES (gen_random_uuid(), $1, $2, 'compliance_skip',
                       NOW(), '{"skipped": true}'::jsonb)""",
                    campaign_id, str(phone),
                )
        except Exception:
            logger.warning(
                "Failed to record compliance skip for phone_hash=%s",
                hash_phone(str(phone)),
            )

    async def count_calls_this_week(self, phone_e164: str) -> int:
        """Cuenta llamadas a este numero en la semana actual (Ley 2300: max 2)."""
        try:
            async with self._pool.acquire() as conn:
                count = await conn.fetchval(
                    """SELECT COUNT(*) FROM calls
                       WHERE phone_to = $1
                       AND initiated_at >= date_trunc('week', NOW())
                       AND status NOT IN ('compliance_skip', 'dnc_skip')""",
                    phone_e164,
                )
                return count or 0
        except Exception:
            logger.warning(
                "Failed to count weekly calls for phone_hash=%s",
                hash_phone(phone_e164),
            )
            return 0

    async def save_dlq_batch(self, items: list[dict]) -> None:
        """Persiste items de la Dead Letter Queue."""
        try:
            async with self._pool.acquire() as conn:
                await conn.executemany(
                    """INSERT INTO dead_letter_queue (call_id, reason, phone, attempts, metadata, failed_at)
                       VALUES ($1, $2, $3, $4, $5::jsonb, $6::timestamptz)""",
                    [
                        (
                            item.get("call_id", ""),
                            item.get("reason", ""),
                            item.get("metadata", {}).get("phone", ""),
                            item.get("attempts", 0),
                            json.dumps(item.get("metadata", {})),
                            item.get("failed_at"),
                        )
                        for item in items
                    ],
                )
        except Exception:
            logger.exception("Failed to save DLQ batch (%d items)", len(items))

    async def list_calls_paginated(
        self,
        limit: int = 50,
        offset: int = 0,
        campaign_id: Optional[str] = None,
        call_status: Optional[str] = None,
        amd_label: Optional[int] = None,
    ) -> tuple[list[dict[str, Any]], int]:
        """List calls with filters, newest first.

        Returns ``(rows, total)`` where rows contain the full Call + AMD
        metadata extracted from ``outcome_data``. The AMD fields are
        returned as already-parsed columns so the API layer does not need
        to crack the JSONB.

        Filters:
            campaign_id: limit to one campaign.
            call_status: 'answered' | 'voicemail' | 'no_answer' | 'failed' | ...
            amd_label: 0..4 — filters by the AMD classification label.
        """
        clauses = ["1=1"]
        params: list[Any] = []

        def _add(clause: str, value: Any) -> None:
            params.append(value)
            clauses.append(clause.format(n=len(params)))

        if campaign_id:
            _add("campaign_id = ${n}", campaign_id)
        if call_status:
            _add("status = ${n}", call_status)
        if amd_label is not None:
            _add("(outcome_data->'amd'->>'label')::int = ${n}", amd_label)

        where_sql = " AND ".join(clauses)

        async with self._pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM calls WHERE {where_sql}", *params
            )
            rows = await conn.fetch(
                f"""SELECT
                        id, campaign_id, contact_id, phone_to, agent_id, status,
                        ddi_number_id, ddi_number, conversation_id, sip_call_id,
                        duration_sec, initiated_at, answered_at, completed_at,
                        audio_gcs_url, transcript_gcs_url, transcript_summary,
                        error_msg,
                        outcome_data->'amd'->>'label'         AS amd_label,
                        outcome_data->'amd'->>'label_name'    AS amd_label_name,
                        outcome_data->'amd'->>'confidence'    AS amd_confidence,
                        outcome_data->'amd'->>'rule_triggered' AS amd_rule_triggered,
                        outcome_data->'amd'->>'was_fallback'  AS amd_was_fallback,
                        outcome_data->'amd'->>'latency_ms'    AS amd_latency_ms,
                        outcome_data->'amd'->>'classified_at' AS amd_classified_at,
                        outcome_data
                    FROM calls
                    WHERE {where_sql}
                    ORDER BY initiated_at DESC NULLS LAST
                    LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}""",
                *params, limit, offset,
            )
            return [dict(r) for r in rows], int(total or 0)

    async def get_outcomes_last_24h(self) -> Any:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT
                    EXTRACT(HOUR FROM initiated_at)::int as hour,
                    EXTRACT(DOW FROM initiated_at)::int as weekday,
                    EXTRACT(MONTH FROM initiated_at)::int as month,
                    status, duration_sec
                   FROM calls
                   WHERE initiated_at > NOW() - INTERVAL '24 hours'
                   ORDER BY initiated_at"""
            )
            return [dict(r) for r in rows]

    async def start_flush_loop(self) -> None:
        while True:
            await asyncio.sleep(self._flush_interval)
            await self.flush()

    @staticmethod
    def _row_to_call(row: dict[str, Any]) -> Call:
        return Call(
            id=str(row["id"]),
            campaign_id=str(row["campaign_id"]) if row.get("campaign_id") else "",
            contact_id=row.get("contact_id", 0) or 0,
            phone_to=PhoneNumber(row["phone_to"]),
            status=CallStatus(row["status"]),
            agent_id=row.get("agent_id", ""),
            ddi_number_id=row.get("ddi_number_id"),
            ddi_number=row.get("ddi_number"),
            conversation_id=row.get("conversation_id"),
            sip_call_id=row.get("sip_call_id"),
            duration_sec=row.get("duration_sec"),
            initiated_at=row.get("initiated_at"),
            answered_at=row.get("answered_at"),
            completed_at=row.get("completed_at"),
            audio_gcs_url=row.get("audio_gcs_url"),
            transcript_gcs_url=row.get("transcript_gcs_url"),
            transcript_summary=row.get("transcript_summary"),
            error_msg=row.get("error_msg"),
        )
