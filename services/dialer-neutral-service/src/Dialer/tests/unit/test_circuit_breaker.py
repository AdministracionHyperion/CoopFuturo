"""Unit tests for CircuitBreaker."""

import time
import pytest

from infrastructure.engine.circuit_breaker import CircuitBreaker, CircuitState


class TestCircuitBreaker:
    def test_starts_closed(self):
        cb = CircuitBreaker(threshold=0.15, window=100)
        assert cb.state == CircuitState.CLOSED
        assert not cb.is_open()

    def test_stays_closed_under_threshold(self):
        cb = CircuitBreaker(threshold=0.15, window=100)
        for _ in range(90):
            cb.record_success()
        for _ in range(10):
            cb.record_failure()
        assert cb.state == CircuitState.CLOSED

    def test_opens_at_threshold(self):
        cb = CircuitBreaker(threshold=0.15, window=100)
        for _ in range(85):
            cb.record_success()
        for _ in range(15):
            cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert cb.is_open()

    def test_half_open_after_timeout(self):
        cb = CircuitBreaker(threshold=0.15, window=100, recovery_timeout=0.1)
        for _ in range(80):
            cb.record_success()
        for _ in range(20):
            cb.record_failure()
        assert cb.is_open()
        time.sleep(0.15)
        assert not cb.is_open()
        assert cb.state == CircuitState.HALF_OPEN

    def test_half_open_recovers_on_successes(self):
        cb = CircuitBreaker(
            threshold=0.15, window=100,
            recovery_timeout=0.1, half_open_max_calls=3,
        )
        for _ in range(80):
            cb.record_success()
        for _ in range(20):
            cb.record_failure()
        time.sleep(0.15)
        cb.is_open()

        for _ in range(3):
            cb.record_success()
        assert cb.state == CircuitState.CLOSED

    def test_half_open_reopens_on_failure(self):
        cb = CircuitBreaker(threshold=0.15, window=100, recovery_timeout=0.1)
        for _ in range(80):
            cb.record_success()
        for _ in range(20):
            cb.record_failure()
        time.sleep(0.15)
        cb.is_open()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_failure_rate(self):
        cb = CircuitBreaker(threshold=0.15, window=100)
        for _ in range(80):
            cb.record_success()
        for _ in range(20):
            cb.record_failure()
        assert cb.failure_rate == pytest.approx(0.2)

    def test_reset(self):
        cb = CircuitBreaker(threshold=0.15, window=100)
        for _ in range(100):
            cb.record_failure()
        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_rate == 0.0
