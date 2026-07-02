from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from core.domain.value_objects.call_status import CallStatus
from infrastructure.engine.backpressure import BackpressureController
from infrastructure.engine.call_dispatcher import CallDispatcher
from infrastructure.engine.circuit_breaker import CircuitBreaker
from infrastructure.engine.rate_limiter import TokenBucketRateLimiter
from tests.fixtures.safe_test_values import TEST_ONLY_CO_MOBILE


class _FakeCallRepo:
    def __init__(self) -> None:
        self.buffered = []
        self.updated = []
        self.compliance_skips = []

    async def buffer_call(self, call):
        self.buffered.append(call)

    async def update(self, call):
        self.updated.append(call)

    async def mark_compliance_skip(self, contact):
        self.compliance_skips.append(contact)

    async def flush(self):
        return None

    async def start_flush_loop(self):
        return None


class _ClaimRepo:
    def __init__(self, *, claimed: bool = True, events: list[str] | None = None) -> None:
        self.claimed = claimed
        self.events = events if events is not None else []
        self.calls = []

    async def claim_contact_for_dispatch(self, contact_id: int, **kwargs):
        self.events.append("claim")
        self.calls.append((contact_id, kwargs))
        return self.claimed


class _FakeRotator:
    def __init__(self, events: list[str] | None = None) -> None:
        self.events = events if events is not None else []

    async def get_optimal_number(self, **kwargs):
        self.events.append("rotator")
        return SimpleNamespace(
            ddi=SimpleNamespace(
                phone_number_id="test-phone-number-id",
                phone_number="[PHONE_REDACTED]",
            ),
            jitter_ms=0,
        )


class _FakeProvider:
    def __init__(
        self,
        events: list[str] | None = None,
        *,
        exc: Exception | None = None,
    ) -> None:
        self.events = events if events is not None else []
        self.exc = exc
        self.calls = []

    async def initiate_call(self, **kwargs):
        self.events.append("provider")
        self.calls.append(kwargs)
        if self.exc:
            raise self.exc
        return SimpleNamespace(
            success=True,
            conversation_id="test-conversation-id",
            sip_call_id="test-sip-id",
        )


def _contact() -> SimpleNamespace:
    return SimpleNamespace(
        id=101,
        campaign_id="test-campaign-id",
        phone=TEST_ONLY_CO_MOBILE,
        phone_e164=TEST_ONLY_CO_MOBILE,
        first_name="Test",
        dynamic_vars={"case": "atomic-claim"},
        state="CO",
    )


def _campaign() -> SimpleNamespace:
    return SimpleNamespace(id="test-campaign-id", agent_id="test-agent-id")


def _dispatcher(
    *,
    claim_repo=None,
    provider=None,
    call_repo=None,
    rotator=None,
    compliance=None,
    dnc_checker=None,
) -> CallDispatcher:
    scheduler = MagicMock()
    scheduler.get_current_cps.return_value = 1000
    if compliance is None:
        compliance = MagicMock()
        compliance.is_callable_now.return_value = (True, "ok")
        compliance._repo = None

    return CallDispatcher(
        call_provider=provider or _FakeProvider(),
        number_rotator=rotator or _FakeRotator(),
        call_repo=call_repo or _FakeCallRepo(),
        contact_repo=claim_repo,
        rate_limiter=TokenBucketRateLimiter(rate=1000, burst=1000),
        circuit_breaker=CircuitBreaker(),
        backpressure=BackpressureController(),
        scheduler=scheduler,
        compliance=compliance,
        dnc_checker=dnc_checker,
    )


@pytest.mark.asyncio
async def test_dispatcher_claims_before_rotator_and_provider():
    events: list[str] = []
    claim_repo = _ClaimRepo(events=events)
    provider = _FakeProvider(events=events)
    rotator = _FakeRotator(events=events)
    dispatcher = _dispatcher(
        claim_repo=claim_repo,
        provider=provider,
        rotator=rotator,
    )

    await dispatcher._dispatch_call(_contact(), _campaign())

    assert events == ["claim", "rotator", "provider"]
    assert provider.calls
    assert claim_repo.calls == [
        (
            101,
            {
                "campaign_id": "test-campaign-id",
                "expected_status": "pending",
                "next_status": "dispatching",
            },
        )
    ]


@pytest.mark.asyncio
async def test_dispatcher_does_not_call_provider_when_claim_fails(caplog):
    events: list[str] = []
    claim_repo = _ClaimRepo(claimed=False, events=events)
    provider = _FakeProvider(events=events)
    call_repo = _FakeCallRepo()
    dispatcher = _dispatcher(
        claim_repo=claim_repo,
        provider=provider,
        call_repo=call_repo,
    )
    contact = _contact()

    with caplog.at_level("INFO"):
        await dispatcher._dispatch_call(contact, _campaign())

    assert events == ["claim"]
    assert provider.calls == []
    assert call_repo.buffered == []
    assert "not_pending_or_already_claimed" in caplog.text
    assert contact.phone_e164 not in caplog.text


@pytest.mark.asyncio
async def test_dispatcher_fails_closed_without_claim_repository():
    provider = _FakeProvider()
    dispatcher = _dispatcher(claim_repo=None, provider=provider)

    await dispatcher._dispatch_call(_contact(), _campaign())

    assert provider.calls == []
    assert dispatcher.stats.failed == 1


@pytest.mark.asyncio
async def test_provider_exception_after_claim_uses_existing_failure_path():
    claim_repo = _ClaimRepo()
    provider = _FakeProvider(exc=RuntimeError("provider unavailable"))
    call_repo = _FakeCallRepo()
    dispatcher = _dispatcher(
        claim_repo=claim_repo,
        provider=provider,
        call_repo=call_repo,
    )

    await dispatcher._dispatch_call(_contact(), _campaign())

    assert provider.calls
    assert len(call_repo.buffered) == 1
    assert len(call_repo.updated) == 1
    assert call_repo.updated[0].status == CallStatus.FAILED
    assert dispatcher.stats.failed == 1


@pytest.mark.asyncio
async def test_compliance_skip_does_not_claim_or_call_provider():
    claim_repo = _ClaimRepo()
    provider = _FakeProvider()
    call_repo = _FakeCallRepo()
    compliance = MagicMock()
    compliance.is_callable_now.return_value = (False, "closed")
    compliance._repo = None
    dispatcher = _dispatcher(
        claim_repo=claim_repo,
        provider=provider,
        call_repo=call_repo,
        compliance=compliance,
    )

    async def mark_and_stop(contact):
        call_repo.compliance_skips.append(contact)
        dispatcher.stop()

    call_repo.mark_compliance_skip = mark_and_stop
    dispatcher._running = True
    await dispatcher._queue.put(_contact())

    await asyncio.wait_for(dispatcher._consumer(_campaign()), timeout=1.0)

    assert claim_repo.calls == []
    assert provider.calls == []
    assert len(call_repo.compliance_skips) == 1


@pytest.mark.asyncio
async def test_dnc_skip_does_not_claim_or_call_provider():
    claim_repo = _ClaimRepo()
    provider = _FakeProvider()
    call_repo = _FakeCallRepo()
    dnc_checker = MagicMock()
    dnc_checker.is_dnc.return_value = True
    dispatcher = _dispatcher(
        claim_repo=claim_repo,
        provider=provider,
        call_repo=call_repo,
        dnc_checker=dnc_checker,
    )

    async def mark_and_stop(contact):
        call_repo.compliance_skips.append(contact)
        dispatcher.stop()

    call_repo.mark_compliance_skip = mark_and_stop
    dispatcher._running = True
    await dispatcher._queue.put(_contact())

    await asyncio.wait_for(dispatcher._consumer(_campaign()), timeout=1.0)

    assert claim_repo.calls == []
    assert provider.calls == []
    assert len(call_repo.compliance_skips) == 1
