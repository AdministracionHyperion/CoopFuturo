from __future__ import annotations

import argparse
import getpass
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.r02_elevenlabs_twilio_number_agent_sync import (
    BEFORE_BACKUP_PATH,
    DENIED_PATH_MARKERS,
    ELEVENLABS_BASE_URL,
    FINAL_SANITIZED_PATH,
    PHONE_ID_RE,
    PRIVATE_ROOT,
    R02ProviderSyncHttpError,
    R02ProviderSyncPolicyError,
    SyncDecision,
    UrllibElevenLabsSyncClient,
    UrllibTwilioReadOnlyClient,
    agent_path,
    attach_selected_agent_raw_state,
    backup_payload,
    build_final_sanitized_summary,
    collect_read_only_state,
    decide_sync,
    ensure_private_root,
    find_first_id,
    http_status_class,
    phone_path,
    private_state_payload,
    request_json,
    safe_error_category,
    write_json,
    write_sanitized,
)
from tools.twilio_elevenlabs_r02_readonly_inventory import assert_no_sanitized_leaks, normalized_phone, redact_string


APPROVAL_PHRASE = "APPROVE_R02_ELEVENLABS_TWILIO_IMPORT_SCHEMA_RETRY_NO_CALLS"
IMPORT_RETRY_PRIVATE_PATH = PRIVATE_ROOT / "elevenlabs-import-schema-retry.private.json"
IMPORT_RETRY_SANITIZED_PATH = PRIVATE_ROOT / "elevenlabs-import-schema-retry.sanitized.json"
BEFORE_IMPORT_RETRY_PATH = PRIVATE_ROOT / "elevenlabs-before-import-retry.private.json"
AFTER_IMPORT_RETRY_PATH = PRIVATE_ROOT / "elevenlabs-after-import-retry.private.json"
FINAL_IMPORT_RETRY_SANITIZED_PATH = PRIVATE_ROOT / "twilio-elevenlabs-import-schema-retry.sanitized.json"

OFFICIAL_SCHEMA_SOURCE = "official_openapi_CreateTwilioPhoneNumberRequest"
OFFICIAL_SCHEMA_URL = "https://api.elevenlabs.io/openapi.json"


@dataclass(frozen=True)
class ResolvedImportSchema:
    source: str
    confidence: str
    required_fields: tuple[str, ...]
    optional_fields: tuple[str, ...]


class ElevenLabsImportRetryClient(UrllibElevenLabsSyncClient):
    pass


def validate_elevenlabs_import_retry_request(method: str, path: str) -> None:
    normalized_method = method.upper()
    lower = path.lower()
    if any(marker in lower for marker in DENIED_PATH_MARKERS):
        raise R02ProviderSyncPolicyError("Blocked ElevenLabs import retry path marker")
    if (normalized_method, path) in {
        ("GET", "/user"),
        ("GET", "/convai/agents"),
        ("GET", "/convai/phone-numbers"),
        ("POST", "/convai/phone-numbers"),
    }:
        return
    if normalized_method == "GET" and path.startswith("/convai/agents/"):
        return
    if normalized_method == "PATCH" and PHONE_ID_RE.fullmatch(path.rsplit("/", 1)[-1]):
        return
    raise R02ProviderSyncPolicyError(f"ElevenLabs import retry path is not allowlisted: {normalized_method} {path}")


def resolve_official_import_schema() -> ResolvedImportSchema:
    return ResolvedImportSchema(
        source=OFFICIAL_SCHEMA_SOURCE,
        confidence="high",
        required_fields=("phone_number", "label", "sid", "token"),
        optional_fields=("provider", "agent_id", "supports_inbound", "supports_outbound", "region_config"),
    )


def build_official_twilio_import_payload(
    decision: SyncDecision,
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
) -> dict[str, Any]:
    if not decision.twilio_candidate or not decision.twilio_candidate.phone_number:
        raise R02ProviderSyncPolicyError("Twilio Colombia candidate is required")
    payload: dict[str, Any] = {
        "phone_number": decision.twilio_candidate.phone_number,
        "label": "CEDCO R02 Inbound Colombia",
        "provider": "twilio",
        "sid": twilio_account_sid,
        "token": twilio_auth_token,
        "supports_inbound": True,
        "supports_outbound": False,
    }
    if decision.selected_agent and decision.selected_agent.agent_id:
        payload["agent_id"] = decision.selected_agent.agent_id
    return payload


def run_import_schema_retry(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    approval_phrase: str,
    twilio_client: Any,
    elevenlabs_client: Any,
    private_root: Path = PRIVATE_ROOT,
    sanitized_output: Path = FINAL_IMPORT_RETRY_SANITIZED_PATH,
) -> dict[str, Any]:
    private_root = ensure_private_root(private_root)
    private_root.mkdir(parents=True, exist_ok=True)
    schema = resolve_official_import_schema()
    before_state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    before_decision = decide_sync(before_state)
    attach_selected_agent_raw_state(before_state, before_decision, elevenlabs_api_key, elevenlabs_client)
    write_json(private_root / BEFORE_IMPORT_RETRY_PATH.name, backup_payload(before_state))
    write_json(private_root / BEFORE_BACKUP_PATH.name, private_state_payload(before_state, before_decision))

    approval_received = approval_phrase == APPROVAL_PHRASE
    mutation_summary: dict[str, Any] = {
        "generated_at": utc_now(),
        "approval_received": approval_received,
        "schema_source": schema.source,
        "schema_confidence": schema.confidence,
        "schema_required_fields": list(schema.required_fields),
        "import_schema_resolved": schema.confidence == "high",
        "api_key_stored": False,
        "twilio_auth_token_stored": False,
        "twilio_mutation_executed": False,
        "outbound_call_called": False,
        "transcript_audio_accessed": False,
        "import_retry_attempted": False,
        "import_retry_result": "not_attempted",
        "duplicate_already_exists_handled": False,
        "phone_binding_attempted": False,
        "phone_binding_result": "not_attempted",
        "phone_binding_verified": False,
    }
    import_response: Any | None = None
    binding_response: Any | None = None
    target_phone_id: str | None = None

    if not approval_received:
        mutation_summary["blocker"] = "approval_not_received"
    elif not before_decision.twilio_candidate:
        mutation_summary["blocker"] = "twilio_colombia_candidate_not_found"
    elif not before_decision.selected_agent or not before_decision.selected_agent.agent_id:
        mutation_summary["blocker"] = "selected_cedco_agent_not_identified"
    elif before_decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS":
        target_phone_id = before_decision.matched_phone.phone_number_id if before_decision.matched_phone else None
        mutation_summary["import_retry_result"] = "skipped_same_number_already_visible"
    elif not before_decision.import_needed:
        mutation_summary["import_retry_result"] = "skipped_import_not_needed"
    else:
        mutation_summary["import_retry_attempted"] = True
        try:
            import_response = elevenlabs_client.request_json(
                "POST",
                "/convai/phone-numbers",
                elevenlabs_api_key,
                build_official_twilio_import_payload(
                    before_decision,
                    twilio_account_sid=twilio_account_sid,
                    twilio_auth_token=twilio_auth_token,
                ),
            )
            target_phone_id = find_first_id(import_response, "phnum_")
            mutation_summary["import_retry_result"] = "success"
            mutation_summary["import_provider_status_class"] = "2xx"
            mutation_summary["import_response_private"] = import_response
        except R02ProviderSyncHttpError as exc:
            category = import_retry_error_category(exc)
            mutation_summary["import_retry_result"] = category
            mutation_summary["import_provider_status_class"] = http_status_class(exc.status)
            mutation_summary["import_error_body_private"] = exc.response_body
            mutation_summary["import_error_body_sanitized"] = redact_string(exc.response_body or "")
            if category == "duplicate_or_already_exists":
                mutation_summary["duplicate_already_exists_handled"] = True

    after_import_state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    after_import_decision = decide_sync(after_import_state)
    if not target_phone_id:
        target_phone_id = find_target_phone_id(after_import_decision)
    selected_agent_id = before_decision.selected_agent.agent_id if before_decision.selected_agent else None
    if target_phone_id and selected_agent_id:
        binding_already_correct = phone_binding_matches(after_import_state, target_phone_id, selected_agent_id)
        if binding_already_correct:
            mutation_summary["phone_binding_result"] = "skipped_binding_already_correct"
            mutation_summary["phone_binding_verified"] = True
        else:
            mutation_summary["phone_binding_attempted"] = True
            try:
                binding_response = elevenlabs_client.request_json(
                    "PATCH",
                    phone_path(target_phone_id),
                    elevenlabs_api_key,
                    {"agent_id": selected_agent_id},
                )
                mutation_summary["phone_binding_result"] = "success"
                mutation_summary["phone_binding_response_private"] = binding_response
            except R02ProviderSyncHttpError as exc:
                mutation_summary["phone_binding_result"] = safe_error_category(exc)
                mutation_summary["phone_binding_error_status_class"] = http_status_class(exc.status)
                mutation_summary["phone_binding_error_body_private"] = exc.response_body
                mutation_summary["phone_binding_error_body_sanitized"] = redact_string(exc.response_body or "")
    elif not mutation_summary.get("blocker"):
        mutation_summary["phone_binding_result"] = "not_attempted_no_phone_id"

    after_state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    after_decision = decide_sync(after_state)
    attach_selected_agent_raw_state(after_state, after_decision, elevenlabs_api_key, elevenlabs_client)
    write_json(private_root / AFTER_IMPORT_RETRY_PATH.name, private_state_payload(after_state, after_decision))
    if selected_agent_id and target_phone_id and phone_binding_matches(after_state, target_phone_id, selected_agent_id):
        mutation_summary["phone_binding_verified"] = True
    write_json(
        private_root / IMPORT_RETRY_PRIVATE_PATH.name,
        {
            **mutation_summary,
            "import_response_private": import_response,
            "binding_response_private": binding_response,
        },
    )
    sanitized = build_retry_sanitized_summary(before_state, before_decision, after_state, after_decision, mutation_summary)
    write_sanitized(private_root / IMPORT_RETRY_SANITIZED_PATH.name, sanitized)
    write_sanitized(sanitized_output, sanitized)
    return sanitized


def find_target_phone_id(decision: SyncDecision) -> str | None:
    if decision.matched_phone and decision.matched_phone.phone_number_id:
        return decision.matched_phone.phone_number_id
    return None


def phone_binding_matches(state: dict[str, Any], phone_number_id: str, agent_id: str) -> bool:
    return any(
        phone.phone_number_id == phone_number_id and phone.assigned_agent_id == agent_id
        for phone in state.get("elevenlabs_numbers", [])
    )


def import_retry_error_category(exc: R02ProviderSyncHttpError) -> str:
    body = (exc.response_body or "").lower()
    if exc.status == 409 or "already" in body or "duplicate" in body:
        return "duplicate_or_already_exists"
    if exc.status == 422:
        return "import_schema_validation_failed"
    if exc.status in {401, 403}:
        return "auth_or_permission_blocker"
    if exc.status and 500 <= exc.status <= 599:
        return "provider_error"
    return safe_error_category(exc)


def build_retry_sanitized_summary(
    before_state: dict[str, Any],
    before_decision: SyncDecision,
    after_state: dict[str, Any],
    after_decision: SyncDecision,
    mutation_summary: dict[str, Any],
) -> dict[str, Any]:
    base = build_final_sanitized_summary(
        before_state,
        before_decision,
        after_state,
        after_decision,
        {
            "approval_received": mutation_summary.get("approval_received"),
            "import_attempted": mutation_summary.get("import_retry_attempted"),
            "import_result": mutation_summary.get("import_retry_result"),
            "agent_update_attempted": False,
            "agent_update_result": "not_needed_agent_already_configured",
            "phone_binding_attempted": mutation_summary.get("phone_binding_attempted"),
            "phone_binding_result": mutation_summary.get("phone_binding_result"),
            "blocker": mutation_summary.get("blocker"),
        },
    )
    imported_visible = after_decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS"
    summary = {
        **base,
        "goal": "R02-ELEVENLABS-TWILIO-AUTO-2",
        "import_schema_resolved": bool(mutation_summary.get("import_schema_resolved")),
        "import_schema_source": mutation_summary.get("schema_source"),
        "import_schema_required_fields": mutation_summary.get("schema_required_fields"),
        "import_retry_attempted": bool(mutation_summary.get("import_retry_attempted")),
        "import_retry_result": mutation_summary.get("import_retry_result"),
        "import_provider_status_class": mutation_summary.get("import_provider_status_class", "not_attempted"),
        "duplicate_already_exists_handled": bool(mutation_summary.get("duplicate_already_exists_handled")),
        "imported_phone_visible_after_retry": imported_visible,
        "selected_cedco_agent_identified": before_decision.selected_agent is not None,
        "phone_number_binding_attempted": bool(mutation_summary.get("phone_binding_attempted")),
        "phone_number_binding_result": mutation_summary.get("phone_binding_result"),
        "phone_number_binding_verified": bool(mutation_summary.get("phone_binding_verified")),
        "existing_elevenlabs_different_phone_untouched": before_decision.comparison_result
        == "DIFFERENT_NUMBER_IN_ELEVENLABS",
        "safety": {
            **base["safety"],
            "twilio_mutation_executed": False,
            "webhook_mutation_executed": False,
            "new_calls_attempted": False,
            "outbound_call_called": False,
            "transcript_audio_accessed": False,
            "provider_egress_final_state": False,
            "live_calls_final_state": False,
        },
    }
    assert_no_sanitized_leaks(summary)
    return summary


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Retry ElevenLabs Twilio import with resolved official schema.")
    parser.add_argument("--private-root", type=Path, default=PRIVATE_ROOT)
    parser.add_argument("--sanitized-output", type=Path, default=FINAL_IMPORT_RETRY_SANITIZED_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    twilio_account_sid = getpass.getpass("Ingresa el Account SID de Twilio: ")
    twilio_auth_token = getpass.getpass("Ingresa el Auth Token de Twilio: ")
    elevenlabs_api_key = getpass.getpass("Ingresa la API key de ElevenLabs: ")
    print("Primero se ejecutara inventario solo lectura y resolucion de schema.")
    print(
        "Para reintentar la importacion del numero Twilio Colombia en ElevenLabs sin llamadas, "
        f"escribe exactamente {APPROVAL_PHRASE}."
    )
    approval_phrase = getpass.getpass("Frase de aprobacion: ")
    sanitized = run_import_schema_retry(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        approval_phrase=approval_phrase,
        twilio_client=UrllibTwilioReadOnlyClient(),
        elevenlabs_client=ElevenLabsImportRetryClient(),
        private_root=args.private_root,
        sanitized_output=args.sanitized_output,
    )
    print(
        "R02_ELEVENLABS_TWILIO_IMPORT_SCHEMA_RETRY_COMPLETE "
        f"approval_received={str(sanitized['approval_gate_received']).lower()} "
        f"schema_resolved={str(sanitized['import_schema_resolved']).lower()} "
        f"comparison={sanitized['exact_private_number_comparison_result']} "
        f"import_retry_attempted={str(sanitized['import_retry_attempted']).lower()} "
        f"import_retry_result={sanitized['import_retry_result']} "
        f"phone_binding_result={sanitized['phone_number_binding_result']} "
        "calls=false twilio_mutation=false"
    )
    return 0 if sanitized.get("blocker") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
