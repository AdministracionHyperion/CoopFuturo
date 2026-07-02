"""Load tests — verify dispatcher throughput and resilience."""

import asyncio
import time
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from infrastructure.engine.call_dispatcher import CallDispatcher
from infrastructure.engine.rate_limiter import TokenBucketRateLimiter
from infrastructure.engine.circuit_breaker import CircuitBreaker
from infrastructure.engine.backpressure import BackpressureController
from tests.fixtures.safe_test_values import TEST_ONLY_US_NUMBER


def _make_dispatcher(cps: float = 1000.0) -> CallDispatcher:
    mock_provider = AsyncMock()
    mock_provider.initiate_call.return_value = MagicMock(
        success=True, conversation_id="test_conv", sip_call_id="test_sip"
    )

    mock_rotator = AsyncMock()
    mock_rotator.get_optimal_number.return_value = MagicMock(
        ddi=MagicMock(phone_number_id="phone_123", phone_number="[PHONE_REDACTED]"),
        jitter_ms=0,
        predicted_asr=0.85,
        selection_reason="test",
    )

    mock_repo = AsyncMock()
    mock_contact_repo = AsyncMock()
    mock_contact_repo.claim_contact_for_dispatch.return_value = True
    mock_compliance = MagicMock()
    mock_compliance.is_callable_now.return_value = True

    mock_scheduler = MagicMock()
    mock_scheduler.get_current_cps.return_value = int(cps)

    return CallDispatcher(
        call_provider=mock_provider,
        number_rotator=mock_rotator,
        call_repo=mock_repo,
        contact_repo=mock_contact_repo,
        rate_limiter=TokenBucketRateLimiter(rate=cps, burst=cps * 2),
        circuit_breaker=CircuitBreaker(),
        backpressure=BackpressureController(),
        scheduler=mock_scheduler,
        compliance=mock_compliance,
    )


def _make_contact(i: int) -> SimpleNamespace:
    return SimpleNamespace(
        id=i + 1,
        campaign_id="test_campaign",
        phone=TEST_ONLY_US_NUMBER,
        phone_e164=TEST_ONLY_US_NUMBER,
        state="CA",
        dynamic_vars={},
    )


@pytest.mark.asyncio
async def test_1000_concurrent_calls():
    """Dispatcher must handle 1000 calls in <5 seconds with mocks."""
    dispatcher = _make_dispatcher(cps=10000.0)
    campaign = MagicMock(id="test_campaign", agent_id="test_agent")

    contacts = [_make_contact(i) for i in range(1000)]

    start = time.monotonic()
    tasks = [dispatcher._dispatch_call(c, campaign) for c in contacts]
    await asyncio.gather(*tasks)
    elapsed = time.monotonic() - start

    assert elapsed < 5.0, f"1000 calls took {elapsed:.2f}s (too slow)"
    assert dispatcher._provider.initiate_call.call_count == 1000


@pytest.mark.asyncio
async def test_500_concurrent_calls_fast():
    """500 concurrent calls should complete quickly."""
    dispatcher = _make_dispatcher(cps=5000.0)
    campaign = MagicMock(id="test_campaign", agent_id="test_agent")

    contacts = [_make_contact(i) for i in range(500)]

    start = time.monotonic()
    tasks = [dispatcher._dispatch_call(c, campaign) for c in contacts]
    await asyncio.gather(*tasks)
    elapsed = time.monotonic() - start

    assert elapsed < 3.0, f"500 calls took {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_circuit_breaker_opens_on_failures():
    """Circuit breaker must open at 15% error rate."""
    cb = CircuitBreaker(threshold=0.15, window=100)

    for _ in range(85):
        cb.record_success()
    for _ in range(15):
        cb.record_failure()

    assert cb.is_open(), "Circuit breaker should be open at 15% error rate"


@pytest.mark.asyncio
async def test_dispatcher_handles_provider_errors():
    """Dispatcher must continue working after individual call failures."""
    dispatcher = _make_dispatcher()
    campaign = MagicMock(id="camp_1", agent_id="agent_1")

    call_count = 0

    async def failing_call(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count % 3 == 0:
            raise Exception("Simulated failure")
        return MagicMock(success=True, conversation_id=f"conv_{call_count}", sip_call_id="sip")

    dispatcher._provider.initiate_call = failing_call

    contacts = [_make_contact(i) for i in range(30)]
    tasks = [dispatcher._dispatch_call(c, campaign) for c in contacts]
    await asyncio.gather(*tasks, return_exceptions=True)

    assert dispatcher.stats.failed >= 10
    assert dispatcher.stats.launched >= 20


@pytest.mark.asyncio
async def test_rate_limiter_under_load():
    """Rate limiter with burst=1 should throttle sustained load."""
    from infrastructure.engine.rate_limiter import TokenBucketRateLimiter

    limiter = TokenBucketRateLimiter(rate=50.0, burst=1.0)
    loop = asyncio.get_event_loop()
    await limiter.acquire()
    start = loop.time()
    for _ in range(20):
        await limiter.acquire()
    elapsed = loop.time() - start
    assert elapsed >= 0.2, f"20 calls at 50 CPS post-burst should take ~0.4s, got {elapsed:.2f}s"
