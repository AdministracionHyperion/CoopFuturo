from __future__ import annotations

import re

from core.domain.secrets import validate_synthetic_test_material
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_REF_CONFIG,
    synthetic_material_values,
    synthetic_provider_refs,
)


_API_KEY_LOOKING = re.compile(r"\b(?:sk|xi)[_-][A-Za-z0-9_:-]{12,}\b", re.I)
_AGENT_LOOKING = re.compile(r"\bagent_[A-Za-z0-9_]{12,}\b", re.I)
_NUMBER_LOOKING = re.compile(r"\bphnum_[A-Za-z0-9_]{12,}\b", re.I)
_E164_LOOKING = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")


def test_synthetic_values_are_marked_test_only() -> None:
    assert synthetic_material_values()
    for material in synthetic_material_values():
        assert "TEST_ONLY" in material
        assert validate_synthetic_test_material(material) == material


def test_synthetic_values_are_not_api_key_looking() -> None:
    assert not any(_API_KEY_LOOKING.search(material) for material in synthetic_material_values())


def test_synthetic_values_are_not_agent_id_looking() -> None:
    assert not any(_AGENT_LOOKING.search(material) for material in synthetic_material_values())


def test_synthetic_values_are_not_number_id_looking() -> None:
    assert not any(_NUMBER_LOOKING.search(material) for material in synthetic_material_values())


def test_synthetic_values_are_not_e164() -> None:
    assert not any(_E164_LOOKING.search(material) for material in synthetic_material_values())


def test_synthetic_refs_declare_elevenlabs_and_sip_refs() -> None:
    refs = synthetic_provider_refs()

    assert refs.api_key_ref_declared is True
    assert refs.agent_ref_declared is True
    assert refs.phone_number_ref_declared is True
    assert refs.webhook_secret_ref_declared is True
    assert refs.workspace_ref_declared is True
    assert refs.sip_trunk_ref_declared is True
    assert refs.sip_provider_config_ref_declared is True
    assert SAFE_PROVIDER_REF_CONFIG["ELEVENLABS_PROVIDER_EGRESS_ENABLED"] == "false"
