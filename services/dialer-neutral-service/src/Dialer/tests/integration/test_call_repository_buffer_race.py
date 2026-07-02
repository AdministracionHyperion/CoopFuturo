"""Regression test for the buffer_call / update race condition.

Before the fix, ``CallDispatcher._dispatch_call`` executed this sequence:

    await self._repo.buffer_call(call)            # queue the insert
    result = await self._provider.initiate_call(...)   # slow
    call.mark_initiated(result.conversation_id, ddi)
    await self._repo.update(call)                 # silent UPDATE

``buffer_call`` appends to an in-memory batch that the flush loop drains
every 2 seconds. If ``update`` fires before the flush runs (the common
case, since ``initiate_call`` typically completes in <2 s), the UPDATE
matches zero rows and silently no-ops. The final row never shows up in
the ``calls`` table, the webhook handler cannot find it, and the
end-to-end audit trail is broken.

The fix converts ``update`` into an UPSERT on the primary key so it
persists the row regardless of whether the batch flusher beat us to it.
This test reproduces the race deterministically and guards the invariant
``update() always leaves the row visible``.

The test runs against the developer's local Postgres (the same instance
the Dialer uses in dev) and is skipped automatically if the DB is not
reachable -- that keeps the unit-test suite offline-friendly.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

import asyncpg
import pytest


# ---------------------------------------------------------------------------
#  Connection parameters
# ---------------------------------------------------------------------------
#
# These mirror the defaults in the Dialer ``.env`` for local dev. The test
# doesn't attempt to spin up a container -- if the DB isn't there, we
# skip so CI and offline dev stay green.
DB_CFG = dict(
    host=os.getenv("TEST_DB_HOST", "localhost"),
    port=int(os.getenv("TEST_DB_PORT", 5433)),
    user=os.getenv("TEST_DB_USER", "dialer"),
    password=os.getenv("TEST_DB_PASSWORD", "dialer_dev"),
    database=os.getenv("TEST_DB_NAME", "dialer"),
)


@pytest.fixture
async def pool() -> asyncpg.Pool:
    try:
        pool = await asyncpg.create_pool(**DB_CFG, min_size=1, max_size=2)
    except Exception as exc:  # noqa: BLE001 — any connection failure
        pytest.skip(f"local dialer DB not reachable: {exc}")
    try:
        yield pool
    finally:
        await pool.close()


@pytest.fixture
async def campaign_id(pool: asyncpg.Pool) -> str:
    """Create an ephemeral campaign so FK on ``calls.campaign_id`` holds,
    and drop it at the end of the test."""
    camp_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO campaigns (id, name, agent_id, status, target_calls)
            VALUES ($1::uuid, 'buffer-race-test', 'agent_test',
                    'draft', 0)
            """,
            camp_id,
        )
    yield camp_id
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM calls WHERE campaign_id::text = $1", camp_id)
        await conn.execute("DELETE FROM campaigns WHERE id::text = $1", camp_id)


class _FakeContact:
    """Minimal duck-typed contact the ``Call.create`` factory expects."""
    def __init__(self, phone: str = "[PHONE_REDACTED]") -> None:
        self.id = 123
        self.phone = phone


class _FakeCampaign:
    """Minimal duck-typed campaign. ``Call.create`` only reads ``id`` and
    ``agent_id``; the repo further persists ``agent_id`` as a string."""
    def __init__(self, campaign_id: str) -> None:
        self.id = campaign_id
        self.agent_id = "agent_test"


def _make_call_entity(campaign_id: str):
    """Build a ``Call`` domain entity fresh for each test. Imported lazily
    so module collection still works on a DB-less dev machine."""
    from core.domain.entities.call import Call
    return Call.create(_FakeContact(), _FakeCampaign(campaign_id))


@pytest.mark.asyncio
async def test_update_upserts_when_buffer_hasnt_flushed(
    pool: asyncpg.Pool, campaign_id: str
) -> None:
    """After buffer_call + update, the row must be visible via
    get_by_conversation_id, even if the flush loop never runs."""
    from adapters.secondary.postgres.call_repository import CallRepository
    from core.domain.entities.ddi import DDI

    # ``flush_interval`` is huge so the background flush never fires
    # during the test -- we're exercising the ``update`` path only.
    repo = CallRepository(pool, flush_interval=3600.0, batch_size=10_000)

    call = _make_call_entity(campaign_id)
    await repo.buffer_call(call)

    # Simulate what CallDispatcher does after a successful initiate_call.
    fake_conv_id = f"conv_test_{uuid.uuid4().hex[:12]}"
    ddi = DDI(
        phone_number_id="phnum_test",
        phone_number="[PHONE_REDACTED]",
        provider="sip_trunk",
        status="active",
    )
    call.mark_initiated(fake_conv_id, ddi)

    await repo.update(call)

    # The fix: update() now upserts, so the row must exist even though
    # the flush loop hasn't run (and won't -- flush_interval=3600).
    fetched = await repo.get_by_conversation_id(fake_conv_id)
    assert fetched is not None, (
        "Regression: update() did not persist the row when the buffer "
        "had not been flushed yet"
    )
    assert fetched.conversation_id == fake_conv_id
    assert fetched.ddi_number_id == "phnum_test"


@pytest.mark.asyncio
async def test_flush_persists_all_metadata(
    pool: asyncpg.Pool, campaign_id: str
) -> None:
    """If a call lands via the flush path (e.g. ``update`` never runs
    because the campaign was force-stopped), the row must still carry
    the metadata that was available at ``buffer_call`` time:
    ``contact_id``, ``ddi_number``, ``error_msg`` and ``compliance_check``.

    Before the fix the buffer INSERT only knew about a 9-column subset,
    so these fields ended up NULL and DLQ triage was blind."""
    from adapters.secondary.postgres.call_repository import CallRepository

    repo = CallRepository(pool, flush_interval=3600.0, batch_size=10_000)

    call = _make_call_entity(campaign_id)
    # Populate the fields the bug used to drop on the floor.
    call.contact_id = 4242
    call.ddi_number = "[PHONE_REDACTED]"
    call.error_msg = "provider returned 503 after 3 retries"
    call.compliance_check = {"dnc": False, "weekly_count": 1, "window": "ok"}

    await repo.buffer_call(call)
    # Skip ``update`` entirely -- this test models the path where the
    # dispatcher died mid-dispatch so the upsert never fires.
    await repo.flush()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT contact_id, ddi_number, error_msg, compliance_check "
            "FROM calls WHERE id = $1::uuid",
            call.id,
        )
    assert row is not None
    assert row["contact_id"] == 4242
    assert row["ddi_number"] == "[PHONE_REDACTED]"
    assert row["error_msg"] == "provider returned 503 after 3 retries"
    # compliance_check comes back as a JSON string from jsonb; parse it.
    import json
    assert json.loads(row["compliance_check"]) == {
        "dnc": False, "weekly_count": 1, "window": "ok",
    }


@pytest.mark.asyncio
async def test_flush_is_idempotent_after_update_upsert(
    pool: asyncpg.Pool, campaign_id: str
) -> None:
    """If the flush eventually runs after update() has already upserted
    the row, it must not fail (ON CONFLICT (id) DO NOTHING) and must
    leave the up-to-date data alone."""
    from adapters.secondary.postgres.call_repository import CallRepository
    from core.domain.entities.ddi import DDI

    repo = CallRepository(pool, flush_interval=3600.0, batch_size=10_000)

    call = _make_call_entity(campaign_id)
    await repo.buffer_call(call)  # row still only in memory

    fake_conv_id = f"conv_test_{uuid.uuid4().hex[:12]}"
    call.mark_initiated(
        fake_conv_id,
        DDI(phone_number_id="phnum_xyz",
            phone_number="[PHONE_REDACTED]",
            provider="sip_trunk", status="active"),
    )
    await repo.update(call)  # upsert: row now in DB with conv_id

    # Force the buffer to flush. The batch still carries the ORIGINAL
    # call snapshot (with conversation_id=None and status='initiated'
    # from Call.create). ON CONFLICT (id) DO NOTHING must swallow it
    # without clobbering the updated row.
    await repo.flush()

    fetched = await repo.get_by_conversation_id(fake_conv_id)
    assert fetched is not None
    assert fetched.conversation_id == fake_conv_id
    assert fetched.ddi_number_id == "phnum_xyz", (
        "flush after update() clobbered the fresh state"
    )
