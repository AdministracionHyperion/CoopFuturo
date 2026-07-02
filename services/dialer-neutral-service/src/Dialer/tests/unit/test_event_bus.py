"""Tests para CallEventBus — event bus asincrono."""

import asyncio
import pytest

from infrastructure.engine.event_bus import CallEventBus
from core.domain.events.call_initiated import CallInitiated
from core.domain.events.call_completed import CallCompleted


class TestEventBus:
    @pytest.mark.asyncio
    async def test_subscribe_and_publish(self):
        bus = CallEventBus()
        received = []

        async def handler(event):
            received.append(event)

        bus.subscribe(CallInitiated, handler)
        event = CallInitiated(
            call_id="c1", campaign_id="camp1", conversation_id="conv1",
            phone_to="[PHONE_REDACTED]", ddi_number_id="ddi1", agent_id="ag1",
        )
        await bus.publish(event)
        assert len(received) == 1
        assert received[0].call_id == "c1"

    @pytest.mark.asyncio
    async def test_multiple_subscribers(self):
        bus = CallEventBus()
        results = []

        async def h1(event):
            results.append("h1")

        async def h2(event):
            results.append("h2")

        bus.subscribe(CallInitiated, h1)
        bus.subscribe(CallInitiated, h2)
        event = CallInitiated(
            call_id="c1", campaign_id="camp1", conversation_id="conv1",
            phone_to="[PHONE_REDACTED]", ddi_number_id="ddi1", agent_id="ag1",
        )
        await bus.publish(event)
        assert "h1" in results
        assert "h2" in results

    @pytest.mark.asyncio
    async def test_failed_handler_does_not_break_others(self):
        bus = CallEventBus()
        results = []

        async def failing_handler(event):
            raise ValueError("Simulated failure")

        async def good_handler(event):
            results.append("ok")

        bus.subscribe(CallInitiated, failing_handler)
        bus.subscribe(CallInitiated, good_handler)

        event = CallInitiated(
            call_id="c1", campaign_id="camp1", conversation_id="conv1",
            phone_to="[PHONE_REDACTED]", ddi_number_id="ddi1", agent_id="ag1",
        )
        errors = await bus.publish(event)
        assert len(errors) == 1
        assert "ok" in results

    @pytest.mark.asyncio
    async def test_no_subscribers(self):
        bus = CallEventBus()
        event = CallCompleted(
            call_id="c1", campaign_id="camp1", conversation_id="conv1",
            status="answered", duration_sec=45.0,
        )
        errors = await bus.publish(event)
        assert errors == []

    @pytest.mark.asyncio
    async def test_unsubscribe(self):
        bus = CallEventBus()
        received = []

        async def handler(event):
            received.append(event)

        bus.subscribe(CallInitiated, handler)
        bus.unsubscribe(CallInitiated, handler)

        event = CallInitiated(
            call_id="c1", campaign_id="camp1", conversation_id="conv1",
            phone_to="[PHONE_REDACTED]", ddi_number_id="ddi1", agent_id="ag1",
        )
        await bus.publish(event)
        assert len(received) == 0

    def test_subscriber_count(self):
        bus = CallEventBus()

        async def h1(e): pass
        async def h2(e): pass

        bus.subscribe(CallInitiated, h1)
        bus.subscribe(CallInitiated, h2)
        bus.subscribe(CallCompleted, h1)
        assert bus.subscriber_count == 3

    def test_clear(self):
        bus = CallEventBus()
        async def h(e): pass
        bus.subscribe(CallInitiated, h)
        bus.clear()
        assert bus.subscriber_count == 0
