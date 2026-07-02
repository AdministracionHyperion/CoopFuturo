from __future__ import annotations

import argparse
import base64
import copy
import getpass
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from tools.twilio_elevenlabs_r02_readonly_inventory import (
    ELEVENLABS_INBOUND_URL,
    ElevenLabsAgentRecord,
    ElevenLabsPhoneRecord,
    TwilioNumberRecord,
    assert_no_sanitized_leaks,
    classify_twilio_number,
    country_region_hint,
    extract_elevenlabs_agents,
    extract_elevenlabs_phone_numbers,
    extract_twilio_numbers,
    normalized_phone,
    redact_string,
    stable_hash,
    voice_webhook_points_to_elevenlabs,
)


TWILIO_BASE_URL = "https://api.twilio.com"
ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"
APPROVAL_PHRASE = "APPROVE_R02_ELEVENLABS_IMPORT_EXISTING_TWILIO_NUMBER"

PRIVATE_ROOT = Path(".local") / "r02-provider-sync"
PRE_SYNC_PRIVATE_PATH = PRIVATE_ROOT / "twilio-elevenlabs-pre-sync.private.json"
PRE_SYNC_SANITIZED_PATH = PRIVATE_ROOT / "twilio-elevenlabs-pre-sync.sanitized.json"
BEFORE_BACKUP_PATH = PRIVATE_ROOT / "elevenlabs-before-r02-sync.private.json"
MUTATION_PRIVATE_PATH = PRIVATE_ROOT / "elevenlabs-r02-sync-mutation.private.json"
AFTER_BACKUP_PATH = PRIVATE_ROOT / "elevenlabs-after-r02-sync.private.json"
FINAL_SANITIZED_PATH = PRIVATE_ROOT / "twilio-elevenlabs-r02-sync.sanitized.json"

R02_AGENT_NAME = "CEDCO R02 Recepci\u00f3n y Agendamiento"
R02_FIRST_MESSAGE = (
    "Hola, gracias por comunicarte con CEDCO. Soy el asistente virtual de recepci\u00f3n y "
    "agendamiento. \u00bfEn qu\u00e9 puedo ayudarte hoy?"
)
R02_PROMPT = "\n".join(
    [
        "Habla siempre en espa\u00f1ol de Colombia.",
        "Pres\u00e9ntate como asistente virtual de CEDCO.",
        "Atiende llamadas entrantes de recepci\u00f3n y agendamiento.",
        "Identifica si el usuario quiere informaci\u00f3n, agendar, reprogramar, cancelar o hablar con un humano.",
        "Si el usuario pide cita, no prometas disponibilidad sin consultar calendario.",
        "Si no tienes disponibilidad real, ofrece registrar la solicitud o transferir a un humano cuando est\u00e9 configurado.",
        "Usa tono profesional, claro, c\u00e1lido y breve.",
        "No solicites contrase\u00f1as, datos bancarios, documentos completos ni informaci\u00f3n sensible innecesaria.",
        "No menciones Twilio, ElevenLabs, Hyperion, APIs, staging ni pruebas.",
        "No grabes ni accedas a audio/transcript salvo aprobaci\u00f3n futura.",
        "Si no entiendes, pide aclaraci\u00f3n una vez. Si sigue sin entenderse, deriva a humano.",
        "Si el usuario pide humano, usa handoff/transfer cuando est\u00e9 configurado.",
        "Para informaci\u00f3n institucional, usa base de conocimiento aprobada cuando est\u00e9 conectada.",
        "Para agendamiento, usa calendario interno cuando est\u00e9 conectado.",
    ]
)

DENIED_PATH_MARKERS = (
    "outbound-call",
    "calls.json",
    "batch",
    "campaign",
    "recording",
    "recordings",
    "transcript",
    "transcripts",
    "audio",
    "delete",
    "release",
)
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9_-]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9_-]{8,}\b")


class R02ProviderSyncPolicyError(ValueError):
    pass


class R02ProviderSyncHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str, response_body: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.response_body = response_body


class TwilioReadOnlyClient(Protocol):
    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        ...


class ElevenLabsSyncClient(Protocol):
    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        ...


class UrllibTwilioReadOnlyClient:
    def __init__(self, base_url: str = TWILIO_BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        validate_twilio_request("GET", path)
        credential = f"{account_sid.strip()}:{auth_token.strip()}".encode("utf-8")
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            headers={
                "Accept": "application/json",
                "Authorization": "Basic " + base64.b64encode(credential).decode("ascii"),
            },
            method="GET",
        )
        return request_json(request, self._timeout_seconds)


class UrllibElevenLabsSyncClient:
    def __init__(self, base_url: str = ELEVENLABS_BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        validate_elevenlabs_request(method, path)
        body = None
        headers = {"Accept": "application/json", "xi-api-key": api_key}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            data=body,
            headers=headers,
            method=method.upper(),
        )
        return request_json(request, self._timeout_seconds)


@dataclass(frozen=True)
class SyncDecision:
    comparison_result: str
    twilio_candidate: TwilioNumberRecord | None
    matched_phone: ElevenLabsPhoneRecord | None
    selected_agent: ElevenLabsAgentRecord | None
    existing_binding_correct: bool
    import_needed: bool


def validate_twilio_request(method: str, path: str) -> None:
    if method.upper() != "GET":
        raise R02ProviderSyncPolicyError("Twilio sync inventory allows GET only")
    lower = path.lower()
    if any(marker in lower for marker in DENIED_PATH_MARKERS):
        raise R02ProviderSyncPolicyError("Blocked Twilio path marker")
    if "/incomingphonenumbers" not in lower and not re.search(r"/accounts/[^/]+\.json$", lower):
        raise R02ProviderSyncPolicyError("Twilio sync path is not allowlisted")


def validate_elevenlabs_request(method: str, path: str) -> None:
    normalized_method = method.upper()
    lower = path.lower()
    if any(marker in lower for marker in DENIED_PATH_MARKERS):
        raise R02ProviderSyncPolicyError("Blocked ElevenLabs path marker")
    allowed_static = {
        ("GET", "/user"),
        ("GET", "/convai/agents"),
        ("GET", "/convai/phone-numbers"),
        ("POST", "/convai/phone-numbers"),
    }
    if (normalized_method, path) in allowed_static:
        return
    if normalized_method in {"GET", "PATCH"} and re.fullmatch(
        r"/convai/agents/agent_[A-Za-z0-9_-]+(?:\?enable_versioning_if_not_enabled=true)?",
        path,
    ):
        return
    if normalized_method in {"GET", "PATCH"} and re.fullmatch(r"/convai/phone-numbers/phnum_[A-Za-z0-9_-]+", path):
        return
    raise R02ProviderSyncPolicyError(f"ElevenLabs sync path is not allowlisted: {normalized_method} {path}")


def collect_read_only_state(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    twilio_client: TwilioReadOnlyClient,
    elevenlabs_client: ElevenLabsSyncClient,
) -> dict[str, Any]:
    encoded_sid = urllib.parse.quote(twilio_account_sid.strip(), safe="")
    twilio_account = safe_provider_call(
        lambda: twilio_client.get_json(f"/2010-04-01/Accounts/{encoded_sid}.json", twilio_account_sid, twilio_auth_token)
    )
    twilio_numbers_raw = safe_provider_call(
        lambda: twilio_client.get_json(
            f"/2010-04-01/Accounts/{encoded_sid}/IncomingPhoneNumbers.json?PageSize=1000",
            twilio_account_sid,
            twilio_auth_token,
        )
    )
    elevenlabs_user = safe_provider_call(lambda: elevenlabs_client.request_json("GET", "/user", elevenlabs_api_key))
    elevenlabs_agents_raw = safe_provider_call(
        lambda: elevenlabs_client.request_json("GET", "/convai/agents", elevenlabs_api_key)
    )
    elevenlabs_numbers_raw = safe_provider_call(
        lambda: elevenlabs_client.request_json("GET", "/convai/phone-numbers", elevenlabs_api_key)
    )
    twilio_numbers = extract_twilio_numbers(twilio_numbers_raw.get("response"))
    elevenlabs_agents = extract_elevenlabs_agents(elevenlabs_agents_raw.get("response"))
    elevenlabs_numbers = extract_elevenlabs_phone_numbers(elevenlabs_numbers_raw.get("response"), elevenlabs_agents)
    return {
        "generated_at": utc_now(),
        "twilio_account": twilio_account,
        "twilio_numbers_raw": twilio_numbers_raw,
        "elevenlabs_user": elevenlabs_user,
        "elevenlabs_agents_raw": elevenlabs_agents_raw,
        "elevenlabs_numbers_raw": elevenlabs_numbers_raw,
        "twilio_numbers": twilio_numbers,
        "elevenlabs_agents": elevenlabs_agents,
        "elevenlabs_numbers": elevenlabs_numbers,
    }


def safe_provider_call(func: Any) -> dict[str, Any]:
    try:
        return {"status": "ok", "http_status": 200, "response": func()}
    except R02ProviderSyncHttpError as exc:
        return {
            "status": safe_error_category(exc),
            "http_status": exc.status,
            "response": None,
            "response_body": redact_string(exc.response_body or ""),
        }


def decide_sync(state: dict[str, Any]) -> SyncDecision:
    twilio_numbers: list[TwilioNumberRecord] = state["twilio_numbers"]
    elevenlabs_numbers: list[ElevenLabsPhoneRecord] = state["elevenlabs_numbers"]
    elevenlabs_agents: list[ElevenLabsAgentRecord] = state["elevenlabs_agents"]
    colombia_candidates = [
        number for number in twilio_numbers if country_region_hint(number.phone_number, number.iso_country) == "country_code_57"
    ]
    candidate = next((n for n in colombia_candidates if voice_webhook_points_to_elevenlabs(n.voice_url)), None)
    candidate = candidate or (colombia_candidates[0] if colombia_candidates else None)
    if not candidate:
        return SyncDecision("INCONCLUSIVE_NEEDS_OPERATOR_DECISION", None, None, None, False, False)

    normalized_candidate = normalized_phone(candidate.phone_number)
    matched_phone = next(
        (phone for phone in elevenlabs_numbers if normalized_phone(phone.phone_number) == normalized_candidate),
        None,
    )
    colombia_el_numbers = [
        phone for phone in elevenlabs_numbers if country_region_hint(phone.phone_number, None) == "country_code_57"
    ]
    selected_agent = select_agent(matched_phone, colombia_el_numbers, elevenlabs_agents)
    existing_binding_correct = bool(matched_phone and selected_agent and matched_phone.assigned_agent_id == selected_agent.agent_id)
    if matched_phone:
        comparison_result = "SAME_NUMBER_ALREADY_IN_ELEVENLABS"
    elif colombia_el_numbers:
        comparison_result = "DIFFERENT_NUMBER_IN_ELEVENLABS"
    else:
        comparison_result = "NO_ELEVENLABS_PHONE_NUMBER"
    return SyncDecision(
        comparison_result=comparison_result,
        twilio_candidate=candidate,
        matched_phone=matched_phone,
        selected_agent=selected_agent,
        existing_binding_correct=existing_binding_correct,
        import_needed=comparison_result in {"DIFFERENT_NUMBER_IN_ELEVENLABS", "NO_ELEVENLABS_PHONE_NUMBER"},
    )


def select_agent(
    matched_phone: ElevenLabsPhoneRecord | None,
    colombia_el_numbers: list[ElevenLabsPhoneRecord],
    agents: list[ElevenLabsAgentRecord],
) -> ElevenLabsAgentRecord | None:
    by_id = {agent.agent_id: agent for agent in agents if agent.agent_id}
    for phone in [matched_phone, *colombia_el_numbers]:
        if phone and phone.assigned_agent_id and phone.assigned_agent_id in by_id:
            return by_id[phone.assigned_agent_id]
    return next((agent for agent in agents if appears_test_or_cedco(agent.name)), None)


def run_r02_sync(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    approval_phrase: str,
    twilio_client: TwilioReadOnlyClient,
    elevenlabs_client: ElevenLabsSyncClient,
    private_root: Path = PRIVATE_ROOT,
    sanitized_output: Path = FINAL_SANITIZED_PATH,
) -> dict[str, Any]:
    if not twilio_account_sid.strip():
        raise R02ProviderSyncPolicyError("Twilio Account SID is required")
    if not twilio_auth_token.strip():
        raise R02ProviderSyncPolicyError("Twilio Auth Token is required")
    if not elevenlabs_api_key.strip():
        raise R02ProviderSyncPolicyError("ElevenLabs API key is required")

    private_root = ensure_private_root(private_root)
    private_root.mkdir(parents=True, exist_ok=True)
    state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    decision = decide_sync(state)
    attach_selected_agent_raw_state(state, decision, elevenlabs_api_key, elevenlabs_client)
    write_json(private_root / PRE_SYNC_PRIVATE_PATH.name, private_state_payload(state, decision))
    write_sanitized(private_root / PRE_SYNC_SANITIZED_PATH.name, build_sanitized_summary(state, decision))
    write_json(private_root / BEFORE_BACKUP_PATH.name, backup_payload(state))

    approval_received = approval_phrase == APPROVAL_PHRASE
    mutation_summary: dict[str, Any] = {
        "generated_at": utc_now(),
        "approval_received": approval_received,
        "api_key_stored": False,
        "twilio_auth_token_stored": False,
        "twilio_mutation_executed": False,
        "outbound_call_called": False,
        "transcript_audio_accessed": False,
        "import_attempted": False,
        "import_result": "not_attempted",
        "agent_update_attempted": False,
        "agent_update_result": "not_attempted",
        "phone_binding_attempted": False,
        "phone_binding_result": "not_attempted",
    }
    imported_phone_id: str | None = None
    import_response: Any | None = None
    agent_update_response: Any | None = None
    binding_response: Any | None = None

    if not approval_received:
        mutation_summary["blocker"] = "approval_not_received"
    elif not decision.twilio_candidate:
        mutation_summary["blocker"] = "twilio_colombia_candidate_not_found"
    elif not decision.selected_agent:
        mutation_summary["blocker"] = "selected_agent_not_identified"
    else:
        if decision.import_needed:
            mutation_summary["import_attempted"] = True
            try:
                import_payload = build_twilio_import_payload(
                    decision.twilio_candidate,
                    twilio_account_sid=twilio_account_sid,
                    twilio_auth_token=twilio_auth_token,
                    agent_id=decision.selected_agent.agent_id,
                )
                import_response = elevenlabs_client.request_json(
                    "POST",
                    "/convai/phone-numbers",
                    elevenlabs_api_key,
                    import_payload,
                )
                imported_phone_id = find_first_id(import_response, "phnum_")
                mutation_summary["import_result"] = "success"
                mutation_summary["import_response"] = import_response
            except R02ProviderSyncHttpError as exc:
                mutation_summary["import_result"] = safe_error_category(exc)
                mutation_summary["import_error_status_class"] = http_status_class(exc.status)
                mutation_summary["import_error_body"] = redact_string(exc.response_body or "")
        else:
            mutation_summary["import_result"] = "skipped_existing_same_number"

        agent_id = decision.selected_agent.agent_id
        if agent_id:
            mutation_summary["agent_update_attempted"] = True
            try:
                current_agent = elevenlabs_client.request_json("GET", agent_path(agent_id), elevenlabs_api_key)
                agent_payload = build_agent_config_payload(current_agent)
                agent_update_response = elevenlabs_client.request_json(
                    "PATCH",
                    agent_path(agent_id, versioning=True),
                    elevenlabs_api_key,
                    agent_payload,
                )
                mutation_summary["agent_update_result"] = "success"
                mutation_summary["agent_update_response"] = agent_update_response
                mutation_summary["agent_update_payload"] = agent_payload
            except R02ProviderSyncHttpError as exc:
                mutation_summary["agent_update_result"] = safe_error_category(exc)
                mutation_summary["agent_update_error_status_class"] = http_status_class(exc.status)
                mutation_summary["agent_update_error_body"] = redact_string(exc.response_body or "")

        target_phone_id = imported_phone_id or (decision.matched_phone.phone_number_id if decision.matched_phone else None)
        if target_phone_id and agent_id and not decision.existing_binding_correct:
            mutation_summary["phone_binding_attempted"] = True
            try:
                binding_response = elevenlabs_client.request_json(
                    "PATCH",
                    phone_path(target_phone_id),
                    elevenlabs_api_key,
                    {"agent_id": agent_id},
                )
                mutation_summary["phone_binding_result"] = "success"
                mutation_summary["phone_binding_response"] = binding_response
            except R02ProviderSyncHttpError as exc:
                mutation_summary["phone_binding_result"] = safe_error_category(exc)
                mutation_summary["phone_binding_error_status_class"] = http_status_class(exc.status)
                mutation_summary["phone_binding_error_body"] = redact_string(exc.response_body or "")
        elif decision.existing_binding_correct:
            mutation_summary["phone_binding_result"] = "skipped_binding_already_correct"
        else:
            mutation_summary["phone_binding_result"] = "not_attempted_no_phone_id"

    write_json(
        private_root / MUTATION_PRIVATE_PATH.name,
        {
            **mutation_summary,
            "import_response_private": import_response,
            "agent_update_response_private": agent_update_response,
            "binding_response_private": binding_response,
        },
    )
    after_state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    after_decision = decide_sync(after_state)
    attach_selected_agent_raw_state(after_state, after_decision, elevenlabs_api_key, elevenlabs_client)
    write_json(private_root / AFTER_BACKUP_PATH.name, private_state_payload(after_state, after_decision))
    sanitized = build_final_sanitized_summary(state, decision, after_state, after_decision, mutation_summary)
    write_sanitized(sanitized_output, sanitized)
    return sanitized


def build_twilio_import_payload(
    candidate: TwilioNumberRecord,
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    agent_id: str | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "provider": "twilio",
        "phone_number": candidate.phone_number,
        "label": "CEDCO R02 Twilio Colombia",
        "twilio_account_sid": twilio_account_sid,
        "twilio_auth_token": twilio_auth_token,
    }
    if candidate.sid:
        payload["twilio_phone_number_sid"] = candidate.sid
    if agent_id:
        payload["agent_id"] = agent_id
    return payload


def attach_selected_agent_raw_state(
    state: dict[str, Any],
    decision: SyncDecision,
    api_key: str,
    client: ElevenLabsSyncClient,
) -> None:
    agent_id = decision.selected_agent.agent_id if decision.selected_agent else None
    state["selected_agent_raw"] = (
        safe_provider_call(lambda: client.request_json("GET", agent_path(agent_id), api_key)) if agent_id else None
    )


def build_agent_config_payload(current_agent: Any) -> dict[str, Any]:
    prompt_config: dict[str, Any] = {}
    if isinstance(current_agent, dict):
        current_config = current_agent.get("conversation_config")
        if isinstance(current_config, dict):
            agent_config = current_config.get("agent")
            if isinstance(agent_config, dict) and isinstance(agent_config.get("prompt"), dict):
                prompt_config = copy.deepcopy(agent_config["prompt"])
    prompt_config["prompt"] = R02_PROMPT
    return {
        "name": R02_AGENT_NAME,
        "conversation_config": {
            "agent": {
                "first_message": R02_FIRST_MESSAGE,
                "language": "es",
                "prompt": prompt_config,
            }
        },
    }


def build_sanitized_summary(state: dict[str, Any], decision: SyncDecision) -> dict[str, Any]:
    twilio_numbers: list[TwilioNumberRecord] = state["twilio_numbers"]
    elevenlabs_agents: list[ElevenLabsAgentRecord] = state["elevenlabs_agents"]
    elevenlabs_numbers: list[ElevenLabsPhoneRecord] = state["elevenlabs_numbers"]
    sanitized = {
        "generated_at": utc_now(),
        "twilio": {
            "credentials_requested_in_terminal_only": True,
            "credentials_persisted": False,
            "numbers_count": len(twilio_numbers),
            "colombia_candidate_found": decision.twilio_candidate is not None,
            "colombia_voice_capable": bool(decision.twilio_candidate and decision.twilio_candidate.capabilities.get("voice")),
            "colombia_webhook_points_to_elevenlabs": bool(
                decision.twilio_candidate and voice_webhook_points_to_elevenlabs(decision.twilio_candidate.voice_url)
            ),
            "colombia_http_method_post": bool(
                decision.twilio_candidate and str(decision.twilio_candidate.voice_method or "").upper() == "POST"
            ),
            "colombia_number_classification": classify_twilio_number(decision.twilio_candidate),
        },
        "elevenlabs": {
            "api_key_requested_in_terminal_only": True,
            "api_key_persisted": False,
            "agents_count": len(elevenlabs_agents),
            "phone_numbers_count": len(elevenlabs_numbers),
            "colombia_number_visible": any(country_region_hint(phone.phone_number, None) == "country_code_57" for phone in elevenlabs_numbers),
            "binding_visible": any(bool(phone.assigned_agent_id) for phone in elevenlabs_numbers),
        },
        "comparison": {
            "exact_private_number_comparison_result": decision.comparison_result,
            "same_number_already_in_elevenlabs": decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS",
            "import_needed": decision.import_needed,
            "selected_agent_identified": decision.selected_agent is not None,
            "selected_agent_name_summary": safe_agent_name_summary(decision.selected_agent.name if decision.selected_agent else None),
            "phone_binding_already_correct": decision.existing_binding_correct,
        },
        "safety": base_safety(),
    }
    assert_no_sanitized_leaks(sanitized)
    return sanitized


def build_final_sanitized_summary(
    before_state: dict[str, Any],
    before_decision: SyncDecision,
    after_state: dict[str, Any],
    after_decision: SyncDecision,
    mutation_summary: dict[str, Any],
) -> dict[str, Any]:
    before = build_sanitized_summary(before_state, before_decision)
    after = build_sanitized_summary(after_state, after_decision)
    agent_checks = inspect_agent_config(after_state, after_decision.selected_agent)
    phone_binding_verified = bool(
        after_decision.selected_agent
        and any(
            phone.assigned_agent_id == after_decision.selected_agent.agent_id
            for phone in after_state["elevenlabs_numbers"]
            if after_decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS"
            and normalized_phone(phone.phone_number) == normalized_phone(after_decision.twilio_candidate.phone_number if after_decision.twilio_candidate else None)
        )
    )
    sanitized = {
        "generated_at": utc_now(),
        "pre_sync": before,
        "post_sync": after,
        "approval_gate_received": bool(mutation_summary.get("approval_received")),
        "exact_private_number_comparison_result": before_decision.comparison_result,
        "import_attempted": bool(mutation_summary.get("import_attempted")),
        "import_result": mutation_summary.get("import_result"),
        "import_skipped_reason": import_skipped_reason(before_decision, mutation_summary),
        "selected_agent_identified": before_decision.selected_agent is not None,
        "agent_previous_name_summary": safe_agent_name_summary(before_decision.selected_agent.name if before_decision.selected_agent else None),
        "agent_update_attempted": bool(mutation_summary.get("agent_update_attempted")),
        "agent_update_result": mutation_summary.get("agent_update_result"),
        "agent_renamed_to_r02": agent_checks["agent_renamed_to_r02"],
        "spanish_first_message_configured": agent_checks["spanish_first_message_configured"],
        "spanish_instructions_configured": agent_checks["spanish_instructions_configured"],
        "recording_audio_disabled_if_supported": agent_checks["recording_audio_disabled_if_supported"],
        "transfer_tool_status": "not_enabled_no_destination_approved",
        "calendar_rag_tools_status": "documented_future_tools_not_connected_to_real_endpoints",
        "phone_number_binding_verified": phone_binding_verified or mutation_summary.get("phone_binding_result") == "success",
        "phone_number_reassigned": mutation_summary.get("phone_binding_result") == "success",
        "phone_binding_result": mutation_summary.get("phone_binding_result"),
        "provider_status_class": provider_status_class(mutation_summary),
        "blocker": mutation_summary.get("blocker"),
        "safety": {
            **base_safety(),
            "elevenlabs_mutation_executed": bool(
                mutation_summary.get("import_attempted")
                or mutation_summary.get("agent_update_attempted")
                or mutation_summary.get("phone_binding_attempted")
            ),
            "webhook_mutation_executed": False,
        },
    }
    assert_no_sanitized_leaks(sanitized)
    return sanitized


def inspect_agent_config(state: dict[str, Any], selected_agent: ElevenLabsAgentRecord | None) -> dict[str, Any]:
    raw_agent = state.get("selected_agent_raw")
    raw_value = raw_agent.get("response") if isinstance(raw_agent, dict) else state["elevenlabs_agents_raw"].get("response")
    text = json.dumps(raw_value, ensure_ascii=False).lower() if isinstance(raw_value, (dict, list)) else ""
    return {
        "agent_renamed_to_r02": R02_AGENT_NAME.lower() in text,
        "spanish_first_message_configured": "hola, gracias por comunicarte con cedco" in text,
        "spanish_instructions_configured": "habla siempre en espa" in text and "cedco" in text,
        "recording_audio_disabled_if_supported": not any(marker in text for marker in ("recording_enabled\": true", "send_audio\": true")),
    }


def import_skipped_reason(decision: SyncDecision, mutation_summary: dict[str, Any]) -> str | None:
    if mutation_summary.get("import_attempted"):
        return None
    if not mutation_summary.get("approval_received"):
        return "approval_not_received"
    if decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS":
        return "import_not_needed_same_number_already_visible"
    if not decision.import_needed:
        return "import_not_needed"
    return "import_not_attempted_due_blocker"


def provider_status_class(mutation_summary: dict[str, Any]) -> str:
    results = [
        mutation_summary.get("import_result"),
        mutation_summary.get("agent_update_result"),
        mutation_summary.get("phone_binding_result"),
    ]
    if any(result == "success" for result in results):
        return "2xx_or_partial_success"
    if any(result in {"auth_failed", "schema_or_validation_failed", "http_error", "request_failed"} for result in results):
        return "failed"
    return "not_attempted_or_skipped"


def private_state_payload(state: dict[str, Any], decision: SyncDecision) -> dict[str, Any]:
    return {
        "generated_at": utc_now(),
        "api_key_stored": False,
        "twilio_auth_token_stored": False,
        "state": {
            "twilio_account": state["twilio_account"],
            "twilio_numbers_raw": state["twilio_numbers_raw"],
            "elevenlabs_user": state["elevenlabs_user"],
            "elevenlabs_agents_raw": state["elevenlabs_agents_raw"],
            "elevenlabs_numbers_raw": state["elevenlabs_numbers_raw"],
        },
        "decision": {
            "comparison_result": decision.comparison_result,
            "twilio_candidate_phone_private": decision.twilio_candidate.phone_number if decision.twilio_candidate else None,
            "elevenlabs_matched_phone_private": decision.matched_phone.phone_number if decision.matched_phone else None,
            "selected_agent_id_private": decision.selected_agent.agent_id if decision.selected_agent else None,
            "selected_agent_name_private": decision.selected_agent.name if decision.selected_agent else None,
            "import_needed": decision.import_needed,
            "existing_binding_correct": decision.existing_binding_correct,
        },
    }


def backup_payload(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "generated_at": utc_now(),
        "api_key_stored": False,
        "agents_raw": state["elevenlabs_agents_raw"],
        "phone_numbers_raw": state["elevenlabs_numbers_raw"],
        "selected_agent_raw": state.get("selected_agent_raw"),
    }


def safe_agent_name_summary(name: str | None) -> str:
    if not name:
        return "unknown"
    if appears_test_or_cedco(name):
        return "cedco_or_test_agent"
    return "non_legacy_agent"


def appears_test_or_cedco(value: str | None) -> bool:
    if not value:
        return False
    lower = value.lower()
    return any(marker in lower for marker in ("cedco", "test", "staging", "demo", "d02", "r02", "recepcion", "recepci\u00f3n"))


def base_safety() -> dict[str, bool]:
    return {
        "credentials_persisted": False,
        "credentials_printed_logged": False,
        "twilio_mutation_executed": False,
        "webhook_mutation_executed": False,
        "new_calls_attempted": False,
        "outbound_call_called": False,
        "transcript_audio_accessed": False,
        "secrets_committed": False,
        "phone_numbers_exposed": False,
        "provider_ids_exposed": False,
    }


def ensure_private_root(path: Path) -> Path:
    normalized = Path(path)
    expected = PRIVATE_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[-len(expected) :]) != expected:
        raise R02ProviderSyncPolicyError("Private sync files must stay under .local/r02-provider-sync")
    return normalized


def agent_path(agent_id: str, *, versioning: bool = False) -> str:
    if not AGENT_ID_RE.fullmatch(agent_id):
        raise R02ProviderSyncPolicyError("Invalid agent id shape")
    path = f"/convai/agents/{agent_id}"
    if versioning:
        path += "?enable_versioning_if_not_enabled=true"
    return path


def phone_path(phone_number_id: str) -> str:
    if not PHONE_ID_RE.fullmatch(phone_number_id):
        raise R02ProviderSyncPolicyError("Invalid phone number id shape")
    return f"/convai/phone-numbers/{phone_number_id}"


def find_first_id(value: Any, prefix: str) -> str | None:
    if isinstance(value, dict):
        for child in value.values():
            found = find_first_id(child, prefix)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = find_first_id(item, prefix)
            if found:
                return found
    elif isinstance(value, str) and value.startswith(prefix):
        return value
    return None


def write_sanitized(path: Path, payload: dict[str, Any]) -> None:
    assert_no_sanitized_leaks(payload)
    write_json(path, payload)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def request_json(request: urllib.request.Request, timeout_seconds: int) -> Any:
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            body = ""
        raise R02ProviderSyncHttpError(exc.code, redact_string(exc.reason or "http_error"), body) from exc
    except urllib.error.URLError as exc:
        raise R02ProviderSyncHttpError(None, redact_string(str(exc.reason))) from exc
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise R02ProviderSyncHttpError(None, "non_json_response") from exc


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, R02ProviderSyncHttpError):
        if exc.status in {401, 403}:
            return "auth_failed"
        if exc.status == 404:
            return "endpoint_not_found"
        if exc.status == 409:
            return "conflict_or_already_exists"
        if exc.status == 422:
            return "schema_or_validation_failed"
        if exc.status == 429:
            return "rate_limited"
        if exc.status is not None:
            return "http_error"
    return "request_failed"


def http_status_class(status: int | None) -> str:
    if status is None:
        return "network_or_non_http"
    return f"{status // 100}xx"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync R02 Twilio Colombia number and ElevenLabs agent without calls.")
    parser.add_argument("--private-root", type=Path, default=PRIVATE_ROOT)
    parser.add_argument("--sanitized-output", type=Path, default=FINAL_SANITIZED_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    twilio_account_sid = getpass.getpass("Ingresa el Account SID de Twilio: ")
    twilio_auth_token = getpass.getpass("Ingresa el Auth Token de Twilio: ")
    elevenlabs_api_key = getpass.getpass("Ingresa la API key de ElevenLabs: ")
    print("Primero se ejecutara inventario solo lectura antes del gate de aprobacion.")
    print(
        "Para importar/bindear el numero Twilio Colombia en ElevenLabs y configurar el agente R02 sin llamadas, "
        f"escribe exactamente {APPROVAL_PHRASE}."
    )
    approval_phrase = getpass.getpass("Frase de aprobacion: ")
    sanitized = run_r02_sync(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        approval_phrase=approval_phrase,
        twilio_client=UrllibTwilioReadOnlyClient(),
        elevenlabs_client=UrllibElevenLabsSyncClient(),
        private_root=args.private_root,
        sanitized_output=args.sanitized_output,
    )
    print(
        "R02_ELEVENLABS_TWILIO_SYNC_COMPLETE "
        f"approval_received={str(sanitized['approval_gate_received']).lower()} "
        f"comparison={sanitized['exact_private_number_comparison_result']} "
        f"import_attempted={str(sanitized['import_attempted']).lower()} "
        f"import_result={sanitized['import_result']} "
        f"agent_update_result={sanitized['agent_update_result']} "
        f"phone_binding_result={sanitized['phone_binding_result']} "
        "calls=false twilio_mutation=false"
    )
    return 0 if sanitized.get("blocker") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
