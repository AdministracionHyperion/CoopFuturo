"""Tests para ColombiaComplianceValidator — Ley 2300 de 2023."""

import pytest
from datetime import datetime, date
from unittest.mock import AsyncMock, patch, MagicMock
import pytz

from infrastructure.compliance.colombia_validator import (
    ColombiaComplianceValidator,
    COT,
    COLOMBIA_SCHEDULE,
)
from tests.fixtures.safe_test_values import (
    TEST_ONLY_CO_MOBILE,
    TEST_ONLY_US_NUMBER,
)

COT_TZ = pytz.timezone("America/Bogota")


class TestColombiaSchedule:
    """Verifica que los horarios legales estan correctos."""

    def test_weekday_schedule(self):
        for day in range(5):
            assert COLOMBIA_SCHEDULE[day] == (7, 19)

    def test_saturday_schedule(self):
        assert COLOMBIA_SCHEDULE[5] == (8, 15)

    def test_sunday_prohibited(self):
        assert COLOMBIA_SCHEDULE[6] is None


class TestColombiaCompliance:
    @pytest.fixture
    def validator(self):
        mock_repo = AsyncMock()
        mock_repo.count_calls_this_week = AsyncMock(return_value=0)
        return ColombiaComplianceValidator(mock_repo)

    def _mock_now(self, year, month, day, hour, minute=30):
        return datetime(year, month, day, hour, minute, 0, tzinfo=COT_TZ)

    @pytest.mark.parametrize("hour,expected", [
        (7, True), (10, True), (14, True), (18, True),
        (6, False), (19, False), (20, False), (3, False),
    ])
    def test_weekday_hours(self, validator, hour, expected):
        dt = self._mock_now(2025, 4, 14, hour)  # Lunes
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            can_call, reason = validator.is_callable_now("[PHONE_REDACTED]")
            assert can_call == expected, f"hour={hour}: {reason}"

    @pytest.mark.parametrize("hour,expected", [
        (8, True), (10, True), (14, True),
        (7, False), (15, False), (18, False),
    ])
    def test_saturday_hours(self, validator, hour, expected):
        dt = self._mock_now(2025, 4, 19, hour)  # Sabado
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            can_call, reason = validator.is_callable_now("[PHONE_REDACTED]")
            assert can_call == expected, f"Saturday hour={hour}: {reason}"

    def test_sunday_always_blocked(self, validator):
        dt = self._mock_now(2025, 4, 20, 12)  # Domingo
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            can_call, reason = validator.is_callable_now("[PHONE_REDACTED]")
            assert not can_call
            assert "sunday" in reason

    def test_new_year_holiday_blocked(self, validator):
        dt = self._mock_now(2025, 1, 1, 10)  # 1 enero festivo
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            can_call, reason = validator.is_callable_now("[PHONE_REDACTED]")
            assert not can_call
            assert "holiday" in reason

    def test_christmas_blocked(self, validator):
        dt = self._mock_now(2025, 12, 25, 10)
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            can_call, reason = validator.is_callable_now("[PHONE_REDACTED]")
            assert not can_call
            assert "holiday" in reason

    @pytest.mark.asyncio
    async def test_weekly_limit_ok(self, validator):
        validator._repo.count_calls_this_week.return_value = 1
        ok, count = await validator.check_weekly_limit("[PHONE_REDACTED]")
        assert ok
        assert count == 1

    @pytest.mark.asyncio
    async def test_weekly_limit_exceeded(self, validator):
        validator._repo.count_calls_this_week.return_value = 2
        ok, count = await validator.check_weekly_limit("[PHONE_REDACTED]")
        assert not ok
        assert count == 2

    @pytest.mark.asyncio
    async def test_weekly_limit_exceeded_3_calls(self, validator):
        validator._repo.count_calls_this_week.return_value = 5
        ok, count = await validator.check_weekly_limit("[PHONE_REDACTED]")
        assert not ok
        assert count == 5

    def test_daily_operating_hours_weekday(self, validator):
        dt = self._mock_now(2025, 4, 14, 10)  # Lunes
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            hours = validator.get_daily_operating_hours()
            assert hours == 12.0

    def test_daily_operating_hours_saturday(self, validator):
        dt = self._mock_now(2025, 4, 19, 10)  # Sabado
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            hours = validator.get_daily_operating_hours()
            assert hours == 7.0

    def test_daily_operating_hours_sunday(self, validator):
        dt = self._mock_now(2025, 4, 20, 10)  # Domingo
        with patch("infrastructure.compliance.colombia_validator.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            hours = validator.get_daily_operating_hours()
            assert hours == 0.0

    def test_is_holiday_check(self, validator):
        assert validator.is_holiday(date(2025, 1, 1))
        assert validator.is_holiday(date(2025, 12, 25))
        assert not validator.is_holiday(date(2025, 4, 14))


class TestPhoneNumberColombia:
    def test_colombian_number(self):
        from core.domain.value_objects.phone_number import PhoneNumber
        pn = PhoneNumber(TEST_ONLY_CO_MOBILE)
        assert pn.is_colombian
        assert pn.country_code == "57"

    def test_colombian_mobile(self):
        from core.domain.value_objects.phone_number import PhoneNumber
        pn = PhoneNumber(TEST_ONLY_CO_MOBILE)
        assert pn.is_mobile_co

    def test_colombian_area_code(self):
        from core.domain.value_objects.phone_number import PhoneNumber
        pn = PhoneNumber(TEST_ONLY_CO_MOBILE)
        assert pn.area_code == TEST_ONLY_CO_MOBILE[3:5]

    def test_us_number_not_colombian(self):
        from core.domain.value_objects.phone_number import PhoneNumber
        pn = PhoneNumber(TEST_ONLY_US_NUMBER)
        assert not pn.is_colombian
