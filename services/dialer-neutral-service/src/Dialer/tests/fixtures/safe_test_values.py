"""Synthetic, test-only values for sanitized test suites.

Phone values are generated from libphonenumber example metadata at import time
so this file does not carry customer numbers or hard-coded E.164 literals.
"""

from __future__ import annotations

import phonenumbers
from phonenumbers import PhoneNumberFormat, PhoneNumberType

TEST_ONLY_NOTE = (
    "TEST_ONLY: generated from libphonenumber reserved example metadata; "
    "never use for production dispatch."
)


def _example_e164(region: str, number_type: PhoneNumberType) -> str:
    example = phonenumbers.example_number_for_type(region, number_type)
    if example is None:
        example = phonenumbers.example_number(region)
    if example is None:
        raise RuntimeError(f"No libphonenumber example available for {region}")
    return phonenumbers.format_number(example, PhoneNumberFormat.E164)


TEST_ONLY_CO_MOBILE = _example_e164("CO", PhoneNumberType.MOBILE)
TEST_ONLY_CO_FIXED = _example_e164("CO", PhoneNumberType.FIXED_LINE)
TEST_ONLY_US_NUMBER = _example_e164("US", PhoneNumberType.FIXED_LINE_OR_MOBILE)
TEST_ONLY_GB_NUMBER = _example_e164("GB", PhoneNumberType.FIXED_LINE)
TEST_ONLY_US_NATIONAL = TEST_ONLY_US_NUMBER.removeprefix("+")
TEST_ONLY_INVALID_PHONE_PLACEHOLDER = "[PHONE_REDACTED]"
