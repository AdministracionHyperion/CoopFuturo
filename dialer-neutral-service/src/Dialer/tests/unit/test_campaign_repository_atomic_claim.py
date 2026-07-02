from __future__ import annotations

import pytest

from adapters.secondary.postgres.campaign_repository import CampaignRepository


class _Acquire:
    def __init__(self, conn: "_Conn") -> None:
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _Pool:
    def __init__(self, conn: "_Conn") -> None:
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


class _Conn:
    def __init__(self, rows) -> None:
        self.rows = list(rows)
        self.calls = []

    async def fetchrow(self, sql: str, *args):
        self.calls.append((sql, args))
        return self.rows.pop(0) if self.rows else None


@pytest.mark.asyncio
async def test_claim_contact_for_dispatch_claims_pending_contact():
    conn = _Conn([{"id": 7}])
    repo = CampaignRepository(_Pool(conn))

    claimed = await repo.claim_contact_for_dispatch(
        7,
        campaign_id="test-campaign-id",
        expected_status="pending",
        next_status="dispatching",
    )

    assert claimed is True
    sql, args = conn.calls[0]
    normalized = " ".join(sql.split()).lower()
    assert normalized.startswith("update contacts")
    assert "attempts = attempts + 1" in normalized
    assert "where id = $1 and campaign_id = $3 and status = $4" in normalized
    assert "returning id" in normalized
    assert args == (7, "dispatching", "test-campaign-id", "pending")


@pytest.mark.asyncio
async def test_claim_contact_for_dispatch_returns_false_when_not_pending():
    conn = _Conn([None])
    repo = CampaignRepository(_Pool(conn))

    claimed = await repo.claim_contact_for_dispatch(
        7,
        campaign_id="test-campaign-id",
    )

    assert claimed is False


@pytest.mark.asyncio
async def test_claim_contact_for_dispatch_double_claim_only_first_succeeds():
    conn = _Conn([{"id": 7}, None])
    repo = CampaignRepository(_Pool(conn))

    first = await repo.claim_contact_for_dispatch(7, campaign_id="test-campaign-id")
    second = await repo.claim_contact_for_dispatch(7, campaign_id="test-campaign-id")

    assert first is True
    assert second is False
    assert len(conn.calls) == 2


@pytest.mark.asyncio
async def test_claim_contact_for_dispatch_fallback_is_atomic_without_campaign_scope():
    conn = _Conn([{"id": 7}])
    repo = CampaignRepository(_Pool(conn))

    claimed = await repo.claim_contact_for_dispatch(7)

    assert claimed is True
    sql, args = conn.calls[0]
    normalized = " ".join(sql.split()).lower()
    assert normalized.startswith("update contacts")
    assert "where id = $1 and status = $3" in normalized
    assert "returning id" in normalized
    assert args == (7, "dispatching", "pending")


def test_claim_sql_has_no_select_then_update_race_pattern():
    source = CampaignRepository.claim_contact_for_dispatch.__code__.co_consts
    sql_fragments = [
        value for value in source if isinstance(value, str) and "UPDATE contacts" in value
    ]

    assert sql_fragments
    for sql in sql_fragments:
        before_returning = sql.lower().split("returning", maxsplit=1)[0]
        assert "select" not in before_returning
        assert "where" in before_returning
        assert "status" in before_returning
        assert "returning id" in sql.lower()
