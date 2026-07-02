"""Tests de compliance — Colombia Ley 2300 + DNC checker."""

import pytest
from unittest.mock import AsyncMock

from infrastructure.compliance.colombia_validator import ColombiaComplianceValidator
from infrastructure.compliance.dnc_checker import DNCChecker
from tests.fixtures.safe_test_values import TEST_ONLY_CO_MOBILE, TEST_ONLY_US_NUMBER


class TestDNCChecker:
    def test_empty(self):
        dnc = DNCChecker()
        assert not dnc.is_dnc("[PHONE_REDACTED]")

    def test_add_check(self):
        dnc = DNCChecker()
        dnc.add_number("[PHONE_REDACTED]")
        assert dnc.is_dnc("[PHONE_REDACTED]")
        assert dnc.count == 1

    def test_remove(self):
        dnc = DNCChecker()
        dnc.add_number("[PHONE_REDACTED]")
        dnc.remove_number("[PHONE_REDACTED]")
        assert not dnc.is_dnc("[PHONE_REDACTED]")

    def test_load_numbers(self):
        dnc = DNCChecker()
        dnc.load_numbers([TEST_ONLY_CO_MOBILE, TEST_ONLY_US_NUMBER])
        assert dnc.is_dnc(TEST_ONLY_CO_MOBILE)
        assert dnc.is_dnc(TEST_ONLY_US_NUMBER)
        assert dnc.count == 2


class TestColombiaComplianceBasic:
    def test_instance_created(self):
        v = ColombiaComplianceValidator()
        assert v is not None

    def test_holiday_detection(self):
        from datetime import date
        v = ColombiaComplianceValidator()
        assert v.is_holiday(date(2025, 1, 1))
        assert v.is_holiday(date(2025, 12, 25))
        assert v.is_holiday(date(2025, 7, 20))

    def test_operating_hours_type(self):
        v = ColombiaComplianceValidator()
        hours = v.get_daily_operating_hours()
        assert isinstance(hours, float)
        assert hours >= 0.0

    @pytest.mark.asyncio
    async def test_weekly_limit_no_repo(self):
        v = ColombiaComplianceValidator()
        ok, count = await v.check_weekly_limit("[PHONE_REDACTED]")
        assert ok
        assert count == 0
