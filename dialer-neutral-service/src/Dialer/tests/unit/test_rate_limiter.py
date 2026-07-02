"""Unit tests for TokenBucketRateLimiter."""

import asyncio
import pytest

from infrastructure.engine.rate_limiter import TokenBucketRateLimiter


@pytest.mark.asyncio
async def test_rate_limiter_sequential_after_burst():
    """After initial burst is exhausted, rate limiting kicks in."""
    limiter = TokenBucketRateLimiter(rate=10.0, burst=1.0)
    loop = asyncio.get_event_loop()
    await limiter.acquire()
    start = loop.time()
    for _ in range(10):
        await limiter.acquire()
    elapsed = loop.time() - start
    assert 0.5 <= elapsed <= 2.0, f"Expected ~1s for 10 calls post-burst, got {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_rate_limiter_burst():
    """Burst allows immediate processing up to burst size."""
    limiter = TokenBucketRateLimiter(rate=10.0, burst=20.0)
    loop = asyncio.get_event_loop()
    start = loop.time()
    await asyncio.gather(*[limiter.acquire() for _ in range(20)])
    elapsed = loop.time() - start
    assert elapsed < 1.0, f"Burst should be near-instant, got {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_dynamic_rate_update():
    """Rate can be updated at runtime."""
    limiter = TokenBucketRateLimiter(rate=10.0)
    limiter.update_rate(50.0)
    assert limiter.rate == 50.0
    assert limiter.burst == 100.0


@pytest.mark.asyncio
async def test_rate_limiter_throttles():
    """With burst=1, subsequent calls must wait for token refill."""
    limiter = TokenBucketRateLimiter(rate=5.0, burst=1.0)
    loop = asyncio.get_event_loop()
    await limiter.acquire()
    start = loop.time()
    for _ in range(3):
        await limiter.acquire()
    elapsed = loop.time() - start
    assert elapsed >= 0.3, f"3 calls at 5 CPS with burst=1 should throttle, got {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_rate_limiter_properties():
    limiter = TokenBucketRateLimiter(rate=35.0)
    assert limiter.rate == 35.0
    assert limiter.burst == 70.0
