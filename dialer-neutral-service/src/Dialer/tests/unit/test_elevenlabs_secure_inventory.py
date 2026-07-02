from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[4]
DOC_DIR = ROOT / "docs" / "providers" / "elevenlabs"
REF_DIR = ROOT / "config" / "provider-refs"
REF_FILE = REF_DIR / "elevenlabs.refs.example"
WEBHOOK_TEMPLATE = REF_DIR / "elevenlabs.webhook.expected.example.json"
READINESS_TEMPLATE = REF_DIR / "elevenlabs.provider-readiness.expected.json"

REQUIRED_DOCS = {
    "README.md",
    "ELEVENLABS_SECURE_ACCOUNT_INVENTORY.md",
    "ELEVENLABS_SECRET_REFS.md",
    "ELEVENLABS_WEBHOOK_SIGNATURE_CHECKLIST.md",
    "ELEVENLABS_SANDBOX_VALIDATION_PLAN.md",
    "ELEVENLABS_PROVIDER_EGRESS_APPROVAL.md",
    "ELEVENLABS_GO_NO_GO_CHECKLIST.md",
    "ELEVENLABS_PROVIDER_READINESS_GATES.md",
    "ELEVENLABS_CONFIG_POLICY.md",
    "ELEVENLABS_SECRET_REF_RESOLUTION.md",
    "ELEVENLABS_SECRET_RESOLUTION_GO_NO_GO.md",
    "ELEVENLABS_SYNTHETIC_RESOLUTION_REHEARSAL.md",
    "ELEVENLABS_ACCOUNT_MIGRATION_PLAN.md",
    "TELYACO_DDI_IMPORT_PLAN.md",
    "ELEVENLABS_AGENT_CREATION_CHECKLIST.md",
    "ELEVENLABS_PROVIDER_INPUTS_REQUIRED.md",
    "ELEVENLABS_READONLY_INVENTORY_TOOL.md",
    "ELEVENLABS_PROVIDER_INVENTORY_RUNBOOK.md",
    "ELEVENLABS_DDI_CANDIDATE_MAPPING.md",
    "ELEVENLABS_AGENT_SPEC_DRAFT.md",
    "ELEVENLABS_NO_CALL_PROVISIONING_PLAN.md",
    "ELEVENLABS_AGENT_CREATION_DRAFT_SPEC.md",
    "ELEVENLABS_PHONE_IMPORT_DRAFT_PLAN.md",
    "ELEVENLABS_PROVIDER_MUTATION_GO_NO_GO.md",
    "TELYACO_SIP_TRUNK_VALIDATION_PLAN_NO_REGISTER.md",
    "ELEVENLABS_PROVIDER_MUTATION_READINESS_PACKAGE.md",
    "ELEVENLABS_SELECTED_DDI_PRIVATE_HANDOFF.md",
    "ELEVENLABS_AGENT_DRAFT_FINALIZATION_CHECKLIST.md",
    "ELEVENLABS_PHONE_IMPORT_PRECHECK.md",
    "ELEVENLABS_NO_CALL_MUTATION_WINDOW_PLAN.md",
    "ELEVENLABS_PROVIDER_MUTATION_RESULT_SANITIZED.md",
    "ELEVENLABS_PROVIDER_NEXT_GO_NO_GO.md",
    "ELEVENLABS_OLD_ACCOUNT_DDI_RELEASE_PLAN.md",
    "ELEVENLABS_POST_IMPORT_READINESS.md",
    "ELEVENLABS_FIRST_CALL_GATE.md",
    "ELEVENLABS_COMPLIANCE_HANDOFF_WEBHOOK_DECISIONS.md",
    "ELEVENLABS_FIRST_CONTROLLED_CALL_RESULT.md",
    "ELEVENLABS_POST_CALL_REVIEW.md",
    "ELEVENLABS_D02_CONTROLLED_MVP_CLOSURE.md",
    "ELEVENLABS_AGENT_SPANISH_LOCALIZATION.md",
    "ELEVENLABS_SPANISH_VALIDATION_GATE.md",
    "ELEVENLABS_SPANISH_VALIDATION_CALL_RESULT.md",
    "ELEVENLABS_METADATA_ONLY_POLICY.md",
    "ELEVENLABS_TRANSCRIPT_QA_POLICY.md",
    "ELEVENLABS_AUDIO_POLICY.md",
    "ELEVENLABS_WEBHOOK_SAFE_INGESTION_POLICY.md",
    "ELEVENLABS_WEBHOOK_AUTH_REPLAY_IDEMPOTENCY.md",
    "ELEVENLABS_WEBHOOK_SANITIZER_REHEARSAL.md",
    "ELEVENLABS_PRIVATE_WEBHOOK_STAGING_ENDPOINT.md",
    "ELEVENLABS_PRIVATE_WEBHOOK_VM_VALIDATION.md",
    "ELEVENLABS_PROVIDER_WEBHOOK_CAPABILITY_MATRIX.md",
    "ELEVENLABS_REAL_PROVIDER_WEBHOOK_METADATA_ONLY_READINESS.md",
    "ELEVENLABS_REAL_PROVIDER_WEBHOOK_METADATA_ONLY.md",
    "ELEVENLABS_PROVIDER_WEBHOOK_ROLLBACK.md",
    "ELEVENLABS_PROVIDER_WEBHOOK_DURABLE_EVENTS.md",
    "ELEVENLABS_CALL_INITIATION_FAILURE_HANDLING.md",
    "ELEVENLABS_TRANSFER_TO_NUMBER_HANDOFF.md",
    "ELEVENLABS_R02_PHONE_AGENT_BINDING_READONLY.md",
    "ELEVENLABS_R02_NEXT_AGENT_CONFIG_GATE.md",
    "ELEVENLABS_R02_PRE_SYNC_STATE.md",
    "ELEVENLABS_R02_AGENT_CONFIG_SYNC.md",
    "ELEVENLABS_R02_PHONE_BINDING_STATUS.md",
    "ELEVENLABS_R02_IMPORT_RETRY_PRE_STATE.md",
    "ELEVENLABS_R02_TWILIO_IMPORT_SCHEMA_RETRY.md",
    "ELEVENLABS_R02_NEXT_INBOUND_CALL_GATE.md",
    "ELEVENLABS_R02_CONTROLLED_INBOUND_CALL.md",
    "ELEVENLABS_R02_NEXT_GATES.md",
    "ELEVENLABS_R02_FUNCTIONAL_INBOUND_CALL.md",
    "ELEVENLABS_R02_FUNCTIONAL_CALL_QA.md",
    "ELEVENLABS_WEBHOOK_NEXT_GO_NO_GO.md",
    "ELEVENLABS_PUBLIC_WEBHOOK_THREAT_MODEL.md",
    "ELEVENLABS_PUBLIC_WEBHOOK_STAGING_BLUEPRINT.md",
    "ELEVENLABS_PUBLIC_WEBHOOK_STAGING_EXPOSURE.md",
    "ELEVENLABS_TRAEFIK_PUBLIC_WEBHOOK_STAGING.md",
    "ELEVENLABS_PUBLIC_WEBHOOK_SYNTHETIC_VALIDATION.md",
    "ELEVENLABS_PILOT_SCOPE_AND_LIMITS.md",
    "ELEVENLABS_STOP_PROCEDURE.md",
}
REQUIRED_REF_KEYS = {
    "ELEVENLABS_API_KEY_REF",
    "ELEVENLABS_AGENT_REF",
    "ELEVENLABS_PHONE_NUMBER_REF",
    "ELEVENLABS_WEBHOOK_SECRET_REF",
    "ELEVENLABS_WORKSPACE_REF",
    "ELEVENLABS_PROVIDER_MODE",
    "ELEVENLABS_PROVIDER_EGRESS_ENABLED",
    "ELEVENLABS_LIVE_CALLS_ENABLED",
    "SIP_TRUNK_REF",
    "SIP_PROVIDER_CONFIG_REF",
}

SAFE_REF_VALUE = re.compile(r"^<SECRET_MANAGER_REF_[A-Z0-9_]+>$")
RAW_API_KEY_ASSIGNMENT = re.compile(
    r"(?im)^\s*ELEVENLABS_API_KEY\s*[:=]\s*(?!\s*$|<|\[|REDACTED|PLACEHOLDER|example|changeme)\S+"
)
RAW_WEBHOOK_SECRET_ASSIGNMENT = re.compile(
    r"(?im)^\s*(?:ELEVENLABS_)?WEBHOOK_SECRET\s*[:=]\s*(?!\s*$|<|\[|REDACTED|PLACEHOLDER|example|changeme)\S+"
)
AGENT_ID_TOKEN = re.compile(r"\bagent_[A-Za-z0-9]{12,}\b")
PHONE_NUMBER_ID_TOKEN = re.compile(r"\bphnum_[A-Za-z0-9]{12,}\b")
E164_PHONE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")


def _h9_files() -> list[Path]:
    return sorted(
        [
            *DOC_DIR.glob("*.md"),
            *REF_DIR.glob("elevenlabs.*"),
        ]
    )


def _all_h9_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in _h9_files())


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_refs() -> dict[str, str]:
    refs: dict[str, str] = {}
    for line in REF_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name, value = stripped.split("=", 1)
        refs[name] = value
    return refs


def test_required_elevenlabs_inventory_files_exist() -> None:
    assert {path.name for path in DOC_DIR.glob("*.md")} == REQUIRED_DOCS
    assert REF_FILE.exists()
    assert WEBHOOK_TEMPLATE.exists()
    assert READINESS_TEMPLATE.exists()


def test_docs_and_templates_do_not_assign_raw_api_key_or_webhook_secret() -> None:
    text = _all_h9_text()

    assert not RAW_API_KEY_ASSIGNMENT.search(text)
    assert not RAW_WEBHOOK_SECRET_ASSIGNMENT.search(text)


def test_no_real_looking_agent_id_or_phone_number_id_is_committed() -> None:
    text = _all_h9_text()

    assert not AGENT_ID_TOKEN.search(text)
    assert not PHONE_NUMBER_ID_TOKEN.search(text)


def test_provider_mode_and_egress_defaults_are_disabled() -> None:
    refs = _load_refs()
    readiness = _load_json(READINESS_TEMPLATE)
    inventory = (DOC_DIR / "ELEVENLABS_SECURE_ACCOUNT_INVENTORY.md").read_text(
        encoding="utf-8"
    )

    assert refs["ELEVENLABS_PROVIDER_MODE"] == "disabled"
    assert refs["ELEVENLABS_PROVIDER_EGRESS_ENABLED"] == "false"
    assert refs["ELEVENLABS_LIVE_CALLS_ENABLED"] == "false"
    assert readiness["provider_mode"] == "disabled"
    assert readiness["provider_egress_enabled"] is False
    assert readiness["live_calls_enabled"] is False
    assert "ELEVENLABS_PROVIDER_EGRESS_ENABLED=false" in inventory


def test_no_phone_numbers_or_env_files_are_committed_in_h9_scope() -> None:
    text = _all_h9_text()

    assert not E164_PHONE.search(text)
    assert not any(path.name.lower().startswith(".env") for path in _h9_files())
    assert not any(path.name.lower().endswith(".env") for path in _h9_files())


def test_webhook_template_rejects_unsafe_signature_and_payload_states() -> None:
    webhook = _load_json(WEBHOOK_TEMPLATE)
    text = WEBHOOK_TEMPLATE.read_text(encoding="utf-8")

    assert webhook["webhook_signature_required"] is True
    assert webhook["missing_signature_action"] == "reject"
    assert webhook["invalid_signature_action"] == "reject"
    assert webhook["replay_protection_required"] is True
    assert webhook["raw_payload_persistence"] is False
    assert webhook["payload_sanitizer_required"] is True
    assert webhook["sample_payload"]["transcript"] == "[OMITTED]"
    assert "rawPayload" not in text


def test_refs_file_contains_only_placeholders_or_disabled_gates() -> None:
    refs = _load_refs()

    assert set(refs) == REQUIRED_REF_KEYS
    for name, value in refs.items():
        if name == "ELEVENLABS_PROVIDER_MODE":
            assert value == "disabled"
        elif name in {
            "ELEVENLABS_PROVIDER_EGRESS_ENABLED",
            "ELEVENLABS_LIVE_CALLS_ENABLED",
        }:
            assert value == "false"
        else:
            assert SAFE_REF_VALUE.fullmatch(value), name
