"""Unit tests for BackpressureController."""

import pytest

from infrastructure.engine.backpressure import BackpressureController


class TestBackpressure:
    def test_not_overloaded_initially(self):
        bp = BackpressureController(max_queue_size=1000)
        assert not bp.is_overloaded()
        assert not bp.is_critical()

    def test_overloaded_at_high_watermark(self):
        bp = BackpressureController(max_queue_size=1000, high_watermark=0.8)
        bp.update_depth(800)
        assert bp.is_overloaded()

    def test_critical_at_max(self):
        bp = BackpressureController(max_queue_size=1000)
        bp.update_depth(1000)
        assert bp.is_critical()

    def test_utilization(self):
        bp = BackpressureController(max_queue_size=1000)
        bp.update_depth(500)
        assert bp.utilization == pytest.approx(0.5)

    def test_below_watermark_not_overloaded(self):
        bp = BackpressureController(max_queue_size=1000, high_watermark=0.8)
        bp.update_depth(799)
        assert not bp.is_overloaded()
