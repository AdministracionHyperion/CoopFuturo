"""PostgreSQL campaign repository.

Also hosts the contact-level read/write operations (``bulk_insert_contacts``,
``stream_contacts``, ``mark_contact_attempted``, ``count_pending_contacts``).
These live here because the ``contacts`` table is an implementation detail of
a campaign — callers only interact with contacts through the campaign they
belong to, so a dedicated ``ContactRepository`` class would add indirection
without adding information hiding.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional

import asyncpg

from core.domain.entities.campaign import Campaign, CampaignStatus
from core.use_cases.import_contact_list import Contact


class CampaignRepository:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def save(self, campaign: Campaign) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO campaigns (id, name, agent_id, status, target_calls,
                   calls_launched, calls_answered, calls_failed, config,
                   created_at, updated_at, started_at, completed_at)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                   ON CONFLICT (id) DO UPDATE SET
                   status=EXCLUDED.status, calls_launched=EXCLUDED.calls_launched,
                   calls_answered=EXCLUDED.calls_answered, calls_failed=EXCLUDED.calls_failed,
                   updated_at=EXCLUDED.updated_at, started_at=EXCLUDED.started_at,
                   completed_at=EXCLUDED.completed_at""",
                campaign.id, campaign.name, campaign.agent_id,
                campaign.status.value, campaign.target_calls,
                campaign.calls_launched, campaign.calls_answered,
                campaign.calls_failed, json.dumps(campaign.config),
                campaign.created_at, campaign.updated_at,
                campaign.started_at, campaign.completed_at,
            )

    # ------------------------------------------------------------------
    # SELECT helper with live counters from the ``calls`` table
    # ------------------------------------------------------------------
    #
    # The ``campaigns`` table has denormalised counters (``calls_launched``,
    # ``calls_answered``, ``calls_failed``) that the dispatcher is supposed
    # to bump in memory and flush with ``save()``. They go stale whenever:
    #   * the Dialer restarts mid-campaign,
    #   * calls are inserted/updated out-of-band (backfill scripts, manual
    #     UPDATEs from Ops),
    #   * the webhook handler writes to ``calls`` but never round-trips
    #     through ``save()``.
    #
    # To make the UI honest we compute the counters on every read by
    # LEFT JOINing an aggregate over ``calls``. This is cheap (index on
    # ``calls.campaign_id`` exists) and guarantees the dashboard and the
    # DB are always consistent.
    _LIST_SQL = """
        SELECT c.id,
               c.name,
               c.agent_id,
               c.status,
               c.target_calls,
               COALESCE(stats.launched, c.calls_launched, 0) AS calls_launched,
               COALESCE(stats.answered, c.calls_answered, 0) AS calls_answered,
               COALESCE(stats.failed,   c.calls_failed,   0) AS calls_failed,
               c.config,
               c.created_at,
               c.updated_at,
               c.started_at,
               c.completed_at
          FROM campaigns c
          LEFT JOIN (
                SELECT campaign_id,
                       COUNT(*) FILTER (
                           WHERE status IN ('initiated', 'answered',
                                            'completed', 'failed')
                       )                                                    AS launched,
                       COUNT(*) FILTER (WHERE status IN ('answered',
                                                         'completed'))      AS answered,
                       COUNT(*) FILTER (WHERE status = 'failed')            AS failed
                  FROM calls
                 GROUP BY campaign_id
          ) stats ON stats.campaign_id = c.id
    """

    async def get(self, campaign_id: str) -> Optional[Campaign]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                self._LIST_SQL + " WHERE c.id = $1",
                campaign_id,
            )
            if not row:
                return None
            return self._row_to_campaign(dict(row))

    async def list_all(self) -> list[Campaign]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                self._LIST_SQL + " ORDER BY c.created_at DESC"
            )
            return [self._row_to_campaign(dict(r)) for r in rows]

    # ------------------------------------------------------------------
    # Contacts
    # ------------------------------------------------------------------

    async def bulk_insert_contacts(
        self, contacts: list[Any], campaign_id: str
    ) -> int:
        """Insert every contact for ``campaign_id`` in a single round-trip.

        Returns the number of rows inserted. The caller is expected to handle
        duplicate phone numbers — there is no ``ON CONFLICT`` clause because
        the ``contacts`` table has no unique constraint on ``phone_e164``
        (a phone can appear in multiple campaigns).
        """
        if not contacts:
            return 0
        async with self._pool.acquire() as conn:
            await conn.executemany(
                """INSERT INTO contacts (campaign_id, phone, phone_e164,
                   first_name, last_name, dynamic_vars, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7)""",
                [
                    (
                        campaign_id, c.phone, c.phone_e164,
                        c.first_name, c.last_name,
                        json.dumps(c.dynamic_vars or {}), c.status,
                    )
                    for c in contacts
                ],
            )
            return len(contacts)

    async def stream_contacts(
        self,
        campaign_id: str,
        *,
        batch_size: int = 100,
        only_pending: bool = True,
    ) -> AsyncIterator[Contact]:
        """Yield contacts for ``campaign_id`` in batches, for the dispatcher.

        This is a **cursor-based iterator**: we keep one DB connection for
        the full duration and stream rows as ``asyncpg`` records. A 1M-row
        campaign never fully materialises in memory.

        ``only_pending=True`` (default) filters to ``status='pending'`` and
        orders by ``created_at`` so reruns pick up where the previous run
        stopped. Set to ``False`` to stream everything (useful for exports).
        """
        status_clause = "AND status = 'pending'" if only_pending else ""
        query = (
            f"""SELECT id, campaign_id, phone, phone_e164, first_name, last_name,
                       timezone, state, dynamic_vars, status, attempts
                FROM contacts
                WHERE campaign_id = $1 {status_clause}
                ORDER BY created_at ASC, id ASC"""
        )
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                # asyncpg's cursor() requires an active transaction.
                async for row in conn.cursor(query, campaign_id, prefetch=batch_size):
                    yield self._row_to_contact(dict(row))

    async def mark_contact_attempted(
        self,
        contact_id: int,
        *,
        status: str = "attempted",
    ) -> None:
        """Bump ``attempts`` and set ``last_attempt_at=NOW()`` for a contact.

        ``status`` values used by the dispatcher:
            'attempted'       → first dial fired (regardless of outcome)
            'answered'        → human picked up
            'voicemail'       → AMD classified as machine/voicemail
            'failed'          → max retries hit
            'compliance_skip' → blocked by Ley 2300 / DNC
        """
        async with self._pool.acquire() as conn:
            await conn.execute(
                """UPDATE contacts
                   SET status = $2,
                       attempts = attempts + 1,
                       last_attempt_at = NOW()
                   WHERE id = $1""",
                contact_id, status,
            )

    async def claim_contact_for_dispatch(
        self,
        contact_id: int,
        *,
        campaign_id: str | None = None,
        expected_status: str = "pending",
        next_status: str = "dispatching",
    ) -> bool:
        """Atomically claim a pending contact before any provider call.

        Returns True only when this worker moved the contact from pending to
        dispatching. A False result means another worker already claimed it,
        so the caller must not dial it.
        """
        async with self._pool.acquire() as conn:
            if campaign_id is not None:
                row = await conn.fetchrow(
                    """UPDATE contacts
                       SET status = $2,
                           attempts = attempts + 1,
                           last_attempt_at = NOW()
                       WHERE id = $1
                         AND campaign_id = $3
                         AND status = $4
                       RETURNING id""",
                    contact_id,
                    next_status,
                    campaign_id,
                    expected_status,
                )
            else:
                row = await conn.fetchrow(
                    """UPDATE contacts
                       SET status = $2,
                           attempts = attempts + 1,
                           last_attempt_at = NOW()
                       WHERE id = $1
                         AND status = $3
                       RETURNING id""",
                    contact_id,
                    next_status,
                    expected_status,
                )
            return row is not None

    async def count_pending_contacts(self, campaign_id: str) -> int:
        """How many contacts still need to be dialed for this campaign."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchval(
                """SELECT COUNT(*) FROM contacts
                   WHERE campaign_id = $1 AND status = 'pending'""",
                campaign_id,
            )
            return int(row or 0)

    async def count_contacts_by_status(
        self, campaign_id: str
    ) -> dict[str, int]:
        """Grouped count for progress UIs. Keys: every status ever seen."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT status, COUNT(*) AS n
                   FROM contacts WHERE campaign_id = $1
                   GROUP BY status""",
                campaign_id,
            )
            return {r["status"]: int(r["n"]) for r in rows}

    # ------------------------------------------------------------------
    # Mapping helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_contact(row: dict[str, Any]) -> Contact:
        dyn = row.get("dynamic_vars") or {}
        if isinstance(dyn, str):
            try:
                dyn = json.loads(dyn)
            except (ValueError, TypeError):
                dyn = {}
        return Contact(
            id=int(row["id"]),
            campaign_id=str(row.get("campaign_id") or ""),
            phone=row.get("phone") or "",
            phone_e164=row.get("phone_e164") or "",
            first_name=row.get("first_name") or "",
            last_name=row.get("last_name") or "",
            timezone=row.get("timezone") or "",
            state=row.get("state") or "",
            dynamic_vars=dyn if isinstance(dyn, dict) else {},
            status=row.get("status") or "pending",
            attempts=int(row.get("attempts") or 0),
        )

    @staticmethod
    def _row_to_campaign(row: dict[str, Any]) -> Campaign:
        config = row.get("config", {})
        if isinstance(config, str):
            config = json.loads(config)
        return Campaign(
            id=str(row["id"]),
            name=row["name"],
            agent_id=row["agent_id"],
            status=CampaignStatus(row["status"]),
            target_calls=row.get("target_calls", 0),
            calls_launched=row.get("calls_launched", 0),
            calls_answered=row.get("calls_answered", 0),
            calls_failed=row.get("calls_failed", 0),
            config=config if isinstance(config, dict) else {},
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
            started_at=row.get("started_at"),
            completed_at=row.get("completed_at"),
        )
