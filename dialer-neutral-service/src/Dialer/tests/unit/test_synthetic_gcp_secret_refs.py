from __future__ import annotations

import re

from tests.fixtures.synthetic_gcp_secret_refs import (
    SAFE_GCP_PROJECT_REF,
    synthetic_gcp_material_values,
    synthetic_gcp_ref_names,
)


_API_KEY_RE = re.compile(r"(?<![A-Za-z0-9])(?:sk|xi)[_-][A-Za-z0-9_:-]{12,}", re.I)
_PROVIDER_ALIAS_RE = re.compile("ag" + "ent" + r"_[A-Za-z0-9_]{12,}")
_NUMBER_ID_RE = re.compile(r"phnum" + r"_[A-Za-z0-9_]{12,}")
_E164_RE = re.compile(r"(?<![A-Za-z0-9.])\+\d[\d\s().-]{7,}\d(?![\w.])")


def test_refs_are_marked_test_only() -> None:
    for material in synthetic_gcp_material_values():
        assert "TEST_ONLY" in material


def test_values_are_not_api_key_looking() -> None:
    assert all(not _API_KEY_RE.search(value) for value in synthetic_gcp_material_values())


def test_values_are_not_service_account_looking() -> None:
    for value in synthetic_gcp_material_values():
        assert "service_account" not in value
        assert "client_email" not in value


def test_values_are_not_private_key_looking() -> None:
    key_marker = "BEGIN " + "PRIVATE KEY"
    assert all(key_marker not in value for value in synthetic_gcp_material_values())


def test_values_are_not_agent_id_looking() -> None:
    assert all(
        not _PROVIDER_ALIAS_RE.search(value)
        for value in synthetic_gcp_material_values()
    )


def test_values_are_not_number_id_looking() -> None:
    assert all(not _NUMBER_ID_RE.search(value) for value in synthetic_gcp_material_values())


def test_values_are_not_e164_or_db_url() -> None:
    for value in synthetic_gcp_material_values():
        assert not _E164_RE.search(value)
        assert "postgres://" not in value
        assert "postgresql://" not in value


def test_safe_gcp_refs_are_placeholders() -> None:
    assert SAFE_GCP_PROJECT_REF == "hyperion/staging/gcp-project-ref"
    assert all(ref.startswith("hyperion/staging/") for ref in synthetic_gcp_ref_names())
