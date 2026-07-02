"""Tests para RetryManager — sistema de reintentos inteligente."""

import asyncio
import time
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from infrastructure.engine.retry_manager import RetryManager, RETRY_DELAYS


def _make_contact(phone="[PHONE_REDACTED]", cid=1):
    return SimpleNamespace(
        id=cid, phone=phone, phone_e164=phone,
        campaign_id="camp_1", agent_id="agent_1",
        attempts=0, dynamic_vars={}, state=None,
    )


def _make_campaign():
    return SimpleNamespace(id="camp_1", agent_id="agent_1")


class TestRetryDelays:
    def test_delay_sequence(self):
        assert RETRY_DELAYS[0] == 0
        assert RETRY_DELAYS[1] == 300
        assert RETRY_DELAYS[2] == 10800
        assert RETRY_DELAYS[3] == -1


class TestRetryManager:
    @pytest.mark.asyncio
    async def test_schedule_first_retry_immediate(self):
        rm = RetryManager(max_retries=4)
        contact = _make_contact()
        campaign = _make_campaign()
        ok = await rm.schedule_retry(contact, campaign, current_attempt=1)
        assert ok
        count = await rm.get_pending_count()
        assert count == 1

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self):
        rm = RetryManager(max_retries=4)
        contact = _make_contact()
        campaign = _make_campaign()
        ok = await rm.schedule_retry(contact, campaign, current_attempt=4)
        assert not ok

    @pytest.mark.asyncio
    async def test_get_next_retry_immediate(self):
        rm = RetryManager(max_retries=4)
        contact = _make_contact()
        campaign = _make_campaign()
        await rm.schedule_retry(contact, campaign, current_attempt=0)
        await asyncio.sleep(0.05)
        result = await rm.get_next_retry()
        assert result is not None
        assert result.phone_e164 == "[PHONE_REDACTED]"
        assert result.attempts == 1

    @pytest.mark.asyncio
    async def test_future_retry_not_returned_yet(self):
        rm = RetryManager(max_retries=4)
        contact = _make_contact()
        campaign = _make_campaign()
        await rm.schedule_retry(contact, campaign, current_attempt=1)
        result = await rm.get_next_retry()
        assert result is None

    @pytest.mark.asyncio
    async def test_multiple_retries_ordered(self):
        rm = RetryManager(max_retries=4)
        c1 = _make_contact("[PHONE_REDACTED]", 1)
        c2 = _make_contact("[PHONE_REDACTED]", 2)
        campaign = _make_campaign()
        await rm.schedule_retry(c1, campaign, current_attempt=0)
        await rm.schedule_retry(c2, campaign, current_attempt=0)
        await asyncio.sleep(0.05)
        r1 = await rm.get_next_retry()
        r2 = await rm.get_next_retry()
        assert r1 is not None
        assert r2 is not None
        phones = {r1.phone_e164, r2.phone_e164}
        assert "[PHONE_REDACTED]" in phones
        assert "[PHONE_REDACTED]" in phones
