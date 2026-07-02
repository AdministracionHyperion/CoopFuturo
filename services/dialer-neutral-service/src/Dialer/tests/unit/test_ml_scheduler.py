"""Unit tests for ML Scheduler."""

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from infrastructure.ml.scheduler_model import MLScheduler, COLOMBIA_CPS_SCHEDULE


class TestMLScheduler:
    def test_base_schedule_returns_cps(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        cps = scheduler.get_current_cps()
        assert 15 <= cps <= 70

    def test_base_schedule_known_hours(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        for (hour, weekday), expected_cps in COLOMBIA_CPS_SCHEDULE.items():
            from unittest.mock import patch
            import datetime as dt_mod
            import pytz
            cot = pytz.timezone("America/Bogota")
            base = dt_mod.datetime(2025, 4, 14, hour, 30, tzinfo=cot)
            days_offset = weekday - base.weekday()
            mock_now = base + dt_mod.timedelta(days=days_offset)
            with patch("infrastructure.ml.scheduler_model.datetime") as mock_dt:
                mock_dt.now.return_value = mock_now
                mock_dt.side_effect = lambda *a, **kw: dt_mod.datetime(*a, **kw)
                cps = scheduler.get_current_cps()
                assert cps == expected_cps, f"Hour {hour} weekday {weekday}: expected {expected_cps}, got {cps}"

    def test_cps_override(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        scheduler.set_cps_override(42)
        assert scheduler.get_current_cps() == 42

    def test_cps_override_none_returns_base(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        scheduler.set_cps_override(None)
        cps = scheduler.get_current_cps()
        assert 15 <= cps <= 70

    def test_record_outcome(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        scheduler.record_outcome(hour=10, contact_rate=0.25, avg_duration=45.0, voicemail_rate=0.3)
        assert 10 in scheduler._recent_rates
        assert len(scheduler._recent_rates[10]) == 1

    def test_record_outcome_caps_at_100(self):
        scheduler = MLScheduler(model_path=Path("/tmp/nonexistent.pkl"))
        for i in range(150):
            scheduler.record_outcome(hour=10, contact_rate=0.2, avg_duration=40.0, voicemail_rate=0.3)
        assert len(scheduler._recent_rates[10]) == 100
