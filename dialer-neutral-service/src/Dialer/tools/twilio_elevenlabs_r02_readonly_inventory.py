from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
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


TWILIO_BASE_URL = "https://api.twilio.com"
ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"
ELEVENLABS_INBOUND_URL = "https://api.us.elevenlabs.io/twilio/inbound_call"
ELEVENLABS_INBOUND_URL_ALIASES = (
    "https://api.us.elevenlabs.io/twilio/inbound_call",
    "https://api.elevenlabs.io/twilio/inbound_call",
)
READONLY_METHOD = "GET"

PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
PHONEISH_RE = re.compile(r"(?<![\w])(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4,}|\d{10,})(?![\w])")
TWILIO_SID_RE = re.compile(r"\b(?:AC|PN|MG|AP|BU|AD|TR|TK|SK|IS)[0-9a-fA-F]{16,}\b")
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")
SECRET_KEY_RE = re.compile(r"(api[_-]?key|authorization|auth[_-]?token|token|secret|password|credential)", re.I)
MUTATION_MARKERS = (
    "delete",
    "update",
    "create",
    "outbound-call",
    "calls.json",
    "messages.json",
    "recordings",
    "transcripts",
)


class ProviderInventoryError(ValueError):
    pass


class ProviderHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status = status


class TwilioReadonlyClient(Protocol):
    def get_json(self, path: str, auth_username: str, auth_secret: str) -> Any:
        ...


class ElevenLabsReadonlyClient(Protocol):
    def get_json(self, path: str, api_key: str) -> Any:
        ...


class UrllibTwilioReadonlyClient:
    def __init__(self, base_url: str = TWILIO_BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, auth_username: str, auth_secret: str) -> Any:
        validate_readonly_path("twilio", READONLY_METHOD, path)
        credential = f"{auth_username.strip()}:{auth_secret.strip()}".encode("utf-8")
        auth = base64.b64encode(credential).decode("ascii")
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            headers={"Accept": "application/json", "Authorization": f"Basic {auth}"},
            method=READONLY_METHOD,
        )
        return _request_json(request, self._timeout_seconds)


class UrllibElevenLabsReadonlyClient:
    def __init__(self, base_url: str = ELEVENLABS_BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, api_key: str) -> Any:
        validate_readonly_path("elevenlabs", READONLY_METHOD, path)
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            headers={"Accept": "application/json", "xi-api-key": api_key},
            method=READONLY_METHOD,
        )
        return _request_json(request, self._timeout_seconds)


@dataclass(frozen=True)
class ProviderEndpointResult:
    provider: str
    name: str
    path: str
    method: str
    status: str
    http_status: int | None
    error_category: str | None
    private_response: Any | None


@dataclass(frozen=True)
class TwilioNumberRecord:
    phone_number: str | None
    sid: str | None
    friendly_name: str | None
    iso_country: str | None
    voice_url: str | None
    voice_method: str | None
    status_callback: str | None
    capabilities: dict[str, Any]
    messaging_service_sid: str | None
    address_sid: str | None
    bundle_sid: str | None
    emergency_status: str | None
    trunk_sid: str | None
    application_sid: str | None
    date_created: str | None


@dataclass(frozen=True)
class ElevenLabsAgentRecord:
    agent_id: str | None
    name: str | None


@dataclass(frozen=True)
class ElevenLabsPhoneRecord:
    phone_number: str | None
    phone_number_id: str | None
    provider: str | None
    label: str | None
    assigned_agent_id: str | None
    assigned_agent_name: str | None


def validate_readonly_path(provider: str, method: str, path: str) -> None:
    if method.upper() != READONLY_METHOD:
        raise ProviderInventoryError(f"{provider} inventory allows GET only")
    lower = path.lower()
    if any(marker in lower for marker in MUTATION_MARKERS):
        raise ProviderInventoryError(f"{provider} inventory blocked non-readonly path")
    if provider == "twilio":
        if (
            "/incomingphonenumbers" not in lower
            and "/balance.json" not in lower
            and not re.search(r"/accounts/[^/]+\.json$", lower)
        ):
            raise ProviderInventoryError("Twilio inventory path is not allowlisted")
    if provider == "elevenlabs":
        allowed = {"/user", "/user/subscription", "/convai/agents", "/convai/phone-numbers"}
        if path not in allowed:
            raise ProviderInventoryError("ElevenLabs inventory path is not allowlisted")


def run_inventory(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    twilio_client: TwilioReadonlyClient,
    elevenlabs_client: ElevenLabsReadonlyClient,
    sanitized_output: Path | None = None,
    twilio_auth_username: str | None = None,
) -> dict[str, Any]:
    if not twilio_account_sid.strip():
        raise ProviderInventoryError("Twilio Account SID is required")
    if not twilio_auth_token.strip():
        raise ProviderInventoryError("Twilio Auth Token is required")
    if not elevenlabs_api_key.strip():
        raise ProviderInventoryError("ElevenLabs API key is required")
    auth_username = (twilio_auth_username or twilio_account_sid).strip()
    if not auth_username:
        raise ProviderInventoryError("Twilio auth username is required")

    twilio_results = collect_twilio_inventory(twilio_account_sid, auth_username, twilio_auth_token, twilio_client)
    elevenlabs_results = collect_elevenlabs_inventory(elevenlabs_api_key, elevenlabs_client)
    twilio_numbers = extract_twilio_numbers(
        next((r.private_response for r in twilio_results if r.name == "incoming_phone_numbers"), None)
    )
    elevenlabs_agents = extract_elevenlabs_agents(
        next((r.private_response for r in elevenlabs_results if r.name == "agents"), None)
    )
    elevenlabs_numbers = extract_elevenlabs_phone_numbers(
        next((r.private_response for r in elevenlabs_results if r.name == "phone_numbers"), None),
        elevenlabs_agents,
    )
    reconciled = reconcile(twilio_numbers, elevenlabs_numbers, elevenlabs_agents)
    sanitized = build_sanitized_output(
        twilio_results=twilio_results,
        elevenlabs_results=elevenlabs_results,
        twilio_numbers=twilio_numbers,
        elevenlabs_agents=elevenlabs_agents,
        elevenlabs_numbers=elevenlabs_numbers,
        reconciliation=reconciled,
    )
    assert_no_sanitized_leaks(sanitized)
    if sanitized_output:
        write_json(sanitized_output, sanitized)
    return sanitized


def collect_twilio_inventory(
    account_sid: str,
    auth_username: str,
    auth_secret: str,
    client: TwilioReadonlyClient,
) -> list[ProviderEndpointResult]:
    encoded_sid = urllib.parse.quote(account_sid.strip(), safe="")
    paths = (
        ("account", f"/2010-04-01/Accounts/{encoded_sid}.json"),
        ("balance", f"/2010-04-01/Accounts/{encoded_sid}/Balance.json"),
        ("incoming_phone_numbers", f"/2010-04-01/Accounts/{encoded_sid}/IncomingPhoneNumbers.json?PageSize=1000"),
    )
    return [
        collect_endpoint(
            provider="twilio",
            name=name,
            path=path,
            getter=lambda p, username=auth_username, secret=auth_secret: client.get_json(p, username, secret),
        )
        for name, path in paths
    ]


def collect_elevenlabs_inventory(
    api_key: str,
    client: ElevenLabsReadonlyClient,
) -> list[ProviderEndpointResult]:
    paths = (
        ("user", "/user"),
        ("subscription", "/user/subscription"),
        ("agents", "/convai/agents"),
        ("phone_numbers", "/convai/phone-numbers"),
    )
    return [
        collect_endpoint(
            provider="elevenlabs",
            name=name,
            path=path,
            getter=lambda p, key=api_key: client.get_json(p, key),
        )
        for name, path in paths
    ]


def collect_endpoint(
    *,
    provider: str,
    name: str,
    path: str,
    getter: Any,
) -> ProviderEndpointResult:
    validate_readonly_path(provider, READONLY_METHOD, path)
    try:
        response = getter(path)
    except ProviderHttpError as exc:
        return ProviderEndpointResult(
            provider=provider,
            name=name,
            path=redact_path(path),
            method=READONLY_METHOD,
            status="unavailable",
            http_status=exc.status,
            error_category=safe_error_category(exc),
            private_response=None,
        )
    except Exception as exc:  # noqa: BLE001
        return ProviderEndpointResult(
            provider=provider,
            name=name,
            path=redact_path(path),
            method=READONLY_METHOD,
            status="failed",
            http_status=None,
            error_category=safe_error_category(exc),
            private_response=None,
        )
    return ProviderEndpointResult(
        provider=provider,
        name=name,
        path=redact_path(path),
        method=READONLY_METHOD,
        status="ok",
        http_status=200,
        error_category=None,
        private_response=response,
    )


def extract_twilio_numbers(response: Any) -> list[TwilioNumberRecord]:
    records = []
    raw_numbers: list[Any] = []
    if isinstance(response, dict):
        value = response.get("incoming_phone_numbers") or response.get("IncomingPhoneNumbers")
        if isinstance(value, list):
            raw_numbers = value
    elif isinstance(response, list):
        raw_numbers = response
    for item in raw_numbers:
        if not isinstance(item, dict):
            continue
        records.append(
            TwilioNumberRecord(
                phone_number=str_or_none(item.get("phone_number") or item.get("phoneNumber")),
                sid=str_or_none(item.get("sid")),
                friendly_name=str_or_none(item.get("friendly_name") or item.get("friendlyName")),
                iso_country=str_or_none(item.get("iso_country") or item.get("isoCountry")),
                voice_url=str_or_none(item.get("voice_url") or item.get("voiceUrl")),
                voice_method=str_or_none(item.get("voice_method") or item.get("voiceMethod")),
                status_callback=str_or_none(item.get("status_callback") or item.get("statusCallback")),
                capabilities=item.get("capabilities") if isinstance(item.get("capabilities"), dict) else {},
                messaging_service_sid=str_or_none(item.get("messaging_service_sid") or item.get("messagingServiceSid")),
                address_sid=str_or_none(item.get("address_sid") or item.get("addressSid")),
                bundle_sid=str_or_none(item.get("bundle_sid") or item.get("bundleSid")),
                emergency_status=str_or_none(item.get("emergency_status") or item.get("emergencyStatus")),
                trunk_sid=str_or_none(item.get("trunk_sid") or item.get("trunkSid")),
                application_sid=str_or_none(item.get("application_sid") or item.get("applicationSid")),
                date_created=str_or_none(item.get("date_created") or item.get("dateCreated")),
            )
        )
    return records


def extract_elevenlabs_agents(response: Any) -> list[ElevenLabsAgentRecord]:
    raw_agents = find_list_by_key(response, "agents")
    agents = []
    for item in raw_agents:
        if not isinstance(item, dict):
            continue
        agents.append(
            ElevenLabsAgentRecord(
                agent_id=str_or_none(item.get("agent_id") or item.get("agentId") or item.get("id")),
                name=str_or_none(item.get("name") or item.get("agent_name") or item.get("agentName")),
            )
        )
    return agents


def extract_elevenlabs_phone_numbers(
    response: Any,
    agents: list[ElevenLabsAgentRecord],
) -> list[ElevenLabsPhoneRecord]:
    raw_numbers = find_list_by_key(response, "phone_numbers") or find_list_by_key(response, "phoneNumbers")
    agent_name_by_id = {agent.agent_id: agent.name for agent in agents if agent.agent_id}
    records = []
    for item in raw_numbers:
        if not isinstance(item, dict):
            continue
        assigned_agent_id, assigned_agent_name = extract_assigned_agent(item)
        if assigned_agent_id and not assigned_agent_name:
            assigned_agent_name = agent_name_by_id.get(assigned_agent_id)
        records.append(
            ElevenLabsPhoneRecord(
                phone_number=str_or_none(item.get("phone_number") or item.get("phoneNumber")),
                phone_number_id=str_or_none(item.get("phone_number_id") or item.get("phoneNumberId") or item.get("id")),
                provider=str_or_none(item.get("provider")),
                label=str_or_none(item.get("label") or item.get("name")),
                assigned_agent_id=assigned_agent_id,
                assigned_agent_name=assigned_agent_name,
            )
        )
    return records


def extract_assigned_agent(record: dict[str, Any]) -> tuple[str | None, str | None]:
    candidates = (
        record.get("assigned_agent"),
        record.get("assignedAgent"),
        record.get("agent"),
        record.get("agent_assignment"),
        record.get("agentAssignment"),
    )
    for candidate in candidates:
        if isinstance(candidate, dict):
            return (
                str_or_none(candidate.get("agent_id") or candidate.get("agentId") or candidate.get("id")),
                str_or_none(candidate.get("name") or candidate.get("agent_name") or candidate.get("agentName")),
            )
        if isinstance(candidate, str):
            return candidate, None
    for key in ("agent_id", "agentId"):
        if record.get(key):
            return str_or_none(record.get(key)), None
    return None, None


def reconcile(
    twilio_numbers: list[TwilioNumberRecord],
    elevenlabs_numbers: list[ElevenLabsPhoneRecord],
    elevenlabs_agents: list[ElevenLabsAgentRecord],
) -> dict[str, Any]:
    colombia_candidates = [number for number in twilio_numbers if country_region_hint(number.phone_number, number.iso_country) == "country_code_57"]
    candidate = next((n for n in colombia_candidates if voice_webhook_points_to_elevenlabs(n.voice_url)), None)
    candidate = candidate or (colombia_candidates[0] if colombia_candidates else None)
    elevenlabs_colombia_numbers = [
        record for record in elevenlabs_numbers if country_region_hint(record.phone_number, None) == "country_code_57"
    ]
    matching_elevenlabs = None
    if candidate and candidate.phone_number:
        matching_elevenlabs = next(
            (record for record in elevenlabs_numbers if normalized_phone(record.phone_number) == normalized_phone(candidate.phone_number)),
            None,
        )
    binding_record = matching_elevenlabs or next((record for record in elevenlabs_colombia_numbers if record.assigned_agent_id), None)
    agent_name = binding_record.assigned_agent_name if binding_record else None
    if binding_record and binding_record.assigned_agent_id and not agent_name:
        agent_name = next((agent.name for agent in elevenlabs_agents if agent.agent_id == binding_record.assigned_agent_id), None)
    legacy_risk = bool(candidate and looks_legacy(candidate.friendly_name)) or bool(agent_name and looks_legacy(agent_name))
    agent_testish = bool(agent_name and looks_test_or_cedco(agent_name))
    binding_visible = bool(binding_record and binding_record.assigned_agent_id)
    webhook_ok = bool(candidate and voice_webhook_points_to_elevenlabs(candidate.voice_url))

    if not candidate:
        result = "INCONCLUSIVE_NEEDS_OPERATOR_DECISION"
    elif legacy_risk:
        result = "DO_NOT_USE_LEGACY_NUMBER"
    elif not webhook_ok:
        result = "NEED_TWILIO_CONFIG_CHANGE"
    elif not matching_elevenlabs:
        result = "NEED_PHONE_NUMBER_IMPORT_IN_ELEVENLABS"
    elif not binding_visible:
        result = "NEED_PHONE_NUMBER_BINDING_CHANGE"
    elif agent_testish:
        result = "SAFE_TO_REUSE_EXISTING_TWILIO_NUMBER_FOR_CEDCO_AFTER_AGENT_CONFIG"
    else:
        result = "NEED_AGENT_CONFIG_ONLY"

    return {
        "twilio_colombia_candidate_found": candidate is not None,
        "twilio_colombia_voice_webhook_points_to_elevenlabs": webhook_ok,
        "twilio_colombia_http_method_post": bool(candidate and str(candidate.voice_method or "").upper() == "POST"),
        "twilio_colombia_status_callback_configured": bool(candidate and candidate.status_callback),
        "twilio_colombia_messaging_attached_to_other_service": (
            bool(candidate.messaging_service_sid) if candidate else "unknown"
        ),
        "twilio_number_classification": classify_twilio_number(candidate) if candidate else "unknown",
        "elevenlabs_colombia_number_visible": bool(elevenlabs_colombia_numbers),
        "elevenlabs_twilio_colombia_number_visible": matching_elevenlabs is not None,
        "elevenlabs_phone_number_agent_binding_visible": binding_visible if elevenlabs_colombia_numbers else "unknown",
        "bound_agent_appears_to_be_test_agent": agent_testish if binding_visible else "unknown",
        "bound_agent_appears_safe_to_convert_to_cedco": (
            (agent_testish and not legacy_risk) if binding_visible else "unknown"
        ),
        "legacy_number_risk": legacy_risk,
        "same_number_seen_in_twilio_and_elevenlabs": matching_elevenlabs is not None,
        "result": result,
    }


def build_sanitized_output(
    *,
    twilio_results: list[ProviderEndpointResult],
    elevenlabs_results: list[ProviderEndpointResult],
    twilio_numbers: list[TwilioNumberRecord],
    elevenlabs_agents: list[ElevenLabsAgentRecord],
    elevenlabs_numbers: list[ElevenLabsPhoneRecord],
    reconciliation: dict[str, Any],
) -> dict[str, Any]:
    twilio_numbers_status = endpoint_status(twilio_results, "incoming_phone_numbers")
    twilio_numbers_count: int | str = len(twilio_numbers) if twilio_numbers_status == "ok" else "unknown"
    twilio_account_status = extract_twilio_account_status(
        next((r.private_response for r in twilio_results if r.name == "account"), None)
    )
    twilio_billing_status = classify_twilio_billing_status(
        twilio_account_status,
        endpoint_status(twilio_results, "balance"),
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory_mode": "twilio_elevenlabs_r02_readonly",
        "http_methods_used": [READONLY_METHOD],
        "twilio": {
            "credentials_requested_in_terminal_only": True,
            "credential_mode": "AUTH_TOKEN_ONLY",
            "credentials_persisted": False,
            "api_key_auth_supported": False,
            "account_auth_status": endpoint_status(twilio_results, "account"),
            "account_status": twilio_account_status or "unknown",
            "account_suspension_billing_status": twilio_billing_status,
            "balance_endpoint_status": endpoint_status(twilio_results, "balance"),
            "balance_readable": endpoint_status(twilio_results, "balance") == "ok",
            "incoming_phone_numbers_status": twilio_numbers_status,
            "endpoints": sanitize_endpoint_results(twilio_results),
            "numbers_count": twilio_numbers_count,
            "numbers_count_known": twilio_numbers_status == "ok",
            "numbers": [sanitize_twilio_number(number) for number in twilio_numbers],
            "colombia_candidate_found": reconciliation["twilio_colombia_candidate_found"],
        },
        "elevenlabs": {
            "api_key_requested_in_terminal_only": True,
            "api_key_persisted": False,
            "api_auth_status": endpoint_status(elevenlabs_results, "user"),
            "endpoints": sanitize_endpoint_results(elevenlabs_results),
            "agents_count": len(elevenlabs_agents),
            "agents": [sanitize_elevenlabs_agent(agent) for agent in elevenlabs_agents],
            "phone_numbers_count": len(elevenlabs_numbers),
            "phone_numbers": [sanitize_elevenlabs_phone(record) for record in elevenlabs_numbers],
            "colombia_number_visible": reconciliation["elevenlabs_colombia_number_visible"],
            "phone_number_agent_binding_visible": reconciliation["elevenlabs_phone_number_agent_binding_visible"],
        },
        "reconciliation": reconciliation,
        "safety": {
            "twilio_mutation_executed": False,
            "elevenlabs_mutation_executed": False,
            "webhook_mutation_executed": False,
            "new_calls_attempted": False,
            "outbound_call_called": False,
            "transcript_audio_accessed": False,
            "real_provider_payload_accessed": False,
            "secrets_committed": False,
            "phone_numbers_exposed": False,
            "provider_ids_exposed": False,
            "sanitized_values_only": True,
        },
    }


def sanitize_endpoint_results(results: list[ProviderEndpointResult]) -> list[dict[str, Any]]:
    return [
        {
            "provider": result.provider,
            "name": result.name,
            "path": result.path,
            "method": result.method,
            "status": result.status,
            "http_status": result.http_status,
            "error_category": result.error_category,
        }
        for result in results
    ]


def sanitize_twilio_number(number: TwilioNumberRecord) -> dict[str, Any]:
    return {
        "phone_ref_hash": stable_hash(normalized_phone(number.phone_number)),
        "phone_number_redacted": redact_phone_label(number.phone_number),
        "sid_hash": stable_hash(number.sid),
        "friendly_name": redact_string(number.friendly_name or ""),
        "country_region_hint": country_region_hint(number.phone_number, number.iso_country),
        "voice_capable": bool(number.capabilities.get("voice")),
        "sms_capable": bool(number.capabilities.get("sms")),
        "mms_capable": bool(number.capabilities.get("mms")),
        "voice_webhook_points_to_elevenlabs": voice_webhook_points_to_elevenlabs(number.voice_url),
        "voice_method_post": str(number.voice_method or "").upper() == "POST",
        "status_callback_configured": bool(number.status_callback),
        "messaging_service_attached": bool(number.messaging_service_sid),
        "address_sid_present": bool(number.address_sid),
        "bundle_sid_present": bool(number.bundle_sid),
        "emergency_status_present": bool(number.emergency_status),
        "trunk_sid_present": bool(number.trunk_sid),
        "application_sid_present": bool(number.application_sid),
        "date_created_present": bool(number.date_created),
        "classification": classify_twilio_number(number),
    }


def sanitize_elevenlabs_agent(agent: ElevenLabsAgentRecord) -> dict[str, Any]:
    name = redact_string(agent.name or "")
    return {
        "agent_id_hash": stable_hash(agent.agent_id),
        "name": name,
        "appears_test_or_cedco": looks_test_or_cedco(name),
        "appears_legacy": looks_legacy(name),
    }


def sanitize_elevenlabs_phone(record: ElevenLabsPhoneRecord) -> dict[str, Any]:
    return {
        "phone_ref_hash": stable_hash(normalized_phone(record.phone_number)),
        "phone_number_redacted": redact_phone_label(record.phone_number),
        "phone_number_id_hash": stable_hash(record.phone_number_id),
        "provider": redact_string(record.provider or "unknown"),
        "label": redact_string(record.label or ""),
        "country_region_hint": country_region_hint(record.phone_number, None),
        "agent_binding_visible": bool(record.assigned_agent_id),
        "assigned_agent_id_hash": stable_hash(record.assigned_agent_id),
        "assigned_agent_name": redact_string(record.assigned_agent_name or ""),
    }


def classify_twilio_number(number: TwilioNumberRecord | None) -> str:
    if number is None:
        return "unknown"
    country_hint = country_region_hint(number.phone_number, number.iso_country)
    if country_hint == "country_code_1":
        return "us_number_ignore"
    if looks_legacy(number.friendly_name):
        return "legacy_nextvoice_or_other_project"
    if country_hint == "country_code_57" and voice_webhook_points_to_elevenlabs(number.voice_url):
        return "candidate_for_cedco_colombia_voice"
    if country_hint == "country_code_57":
        return "unknown"
    return "unknown"


def voice_webhook_points_to_elevenlabs(value: str | None) -> bool:
    if not value:
        return False
    normalized = normalize_url(value)
    return any(normalized == normalize_url(alias) for alias in ELEVENLABS_INBOUND_URL_ALIASES)


def normalize_url(value: str) -> str:
    return value.strip().rstrip("/").lower()


def country_region_hint(phone_number: str | None, iso_country: str | None = None) -> str:
    if iso_country and iso_country.upper() == "CO":
        return "country_code_57"
    if iso_country and iso_country.upper() in {"US", "CA"}:
        return "country_code_1"
    compact = normalized_phone(phone_number)
    if compact.startswith("+57"):
        return "country_code_57"
    if compact.startswith("+1"):
        return "country_code_1"
    if compact.startswith("+"):
        return "other_international"
    return "unknown"


def normalized_phone(phone_number: str | None) -> str:
    if not phone_number:
        return ""
    cleaned = re.sub(r"[^\d+]", "", phone_number)
    if cleaned.startswith("00"):
        return "+" + cleaned[2:]
    return cleaned


def redact_phone_label(phone_number: str | None) -> str:
    hint = country_region_hint(phone_number, None)
    if hint == "unknown":
        return "PHONE_REDACTED"
    return f"{hint}:PHONE_REDACTED"


def looks_test_or_cedco(value: str | None) -> bool:
    if not value:
        return False
    lower = value.lower()
    return any(marker in lower for marker in ("cedco", "test", "staging", "demo", "d02", "r02", "recepcion", "recepción"))


def looks_legacy(value: str | None) -> bool:
    if not value:
        return False
    lower = value.lower()
    return any(marker in lower for marker in ("nextvoice", "legacy", "old", "victoria", "vethosia", "mercagan"))


def endpoint_status(results: list[ProviderEndpointResult], name: str) -> str:
    result = next((item for item in results if item.name == name), None)
    if result is None:
        return "unknown"
    if result.status == "ok":
        return "ok"
    return result.error_category or result.status


def extract_twilio_account_status(response: Any) -> str | None:
    if not isinstance(response, dict):
        return None
    status = str_or_none(response.get("status"))
    if not status:
        return None
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", status).lower()
    return safe or None


def classify_twilio_billing_status(account_status: str | None, balance_endpoint_status: str) -> str:
    if account_status in {"suspended", "closed"}:
        return "TWILIO_ACCOUNT_STILL_SUSPENDED"
    if account_status == "active":
        return "TWILIO_ACCOUNT_ACTIVE"
    if balance_endpoint_status == "auth_failed":
        return "TWILIO_AUTH_FAILED"
    return "TWILIO_BILLING_STATUS_UNKNOWN"


def find_list_by_key(value: Any, key: str) -> list[Any]:
    if isinstance(value, dict):
        item = value.get(key)
        if isinstance(item, list):
            return item
        for child in value.values():
            found = find_list_by_key(child, key)
            if found:
                return found
    if isinstance(value, list):
        return value
    return []


def redact_path(path: str) -> str:
    return redact_string(path)


def redact_string(value: str) -> str:
    redacted = PHONE_RE.sub("PHONE_REDACTED", value)
    redacted = PHONEISH_RE.sub("PHONE_REDACTED", redacted)
    redacted = TWILIO_SID_RE.sub("TWILIO_SID_REDACTED", redacted)
    redacted = AGENT_ID_RE.sub("AGENT_ID_REDACTED", redacted)
    redacted = PHONE_ID_RE.sub("PHONE_NUMBER_ID_REDACTED", redacted)
    return redacted


def stable_hash(value: str | None) -> str | None:
    if not value:
        return None
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def assert_no_sanitized_leaks(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, sort_keys=True)
    if PHONE_RE.search(text):
        raise ProviderInventoryError("Sanitized output contains a phone-number-like value")
    if PHONEISH_RE.search(text):
        raise ProviderInventoryError("Sanitized output contains a phone-number-like value")
    if TWILIO_SID_RE.search(text):
        raise ProviderInventoryError("Sanitized output contains a Twilio SID")
    if AGENT_ID_RE.search(text):
        raise ProviderInventoryError("Sanitized output contains an ElevenLabs agent id")
    if PHONE_ID_RE.search(text):
        raise ProviderInventoryError("Sanitized output contains an ElevenLabs phone number id")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _request_json(request: urllib.request.Request, timeout_seconds: int) -> Any:
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise ProviderHttpError(exc.code, redact_string(exc.reason or "http_error")) from exc
    except urllib.error.URLError as exc:
        raise ProviderHttpError(None, redact_string(str(exc.reason))) from exc
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProviderHttpError(None, "non_json_response") from exc


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, ProviderHttpError):
        if exc.status in {401, 403}:
            return "auth_failed"
        if exc.status == 404:
            return "endpoint_not_found"
        if exc.status == 429:
            return "rate_limited"
        if exc.status is not None:
            return "http_error"
    if isinstance(exc, ProviderInventoryError):
        return "policy_error"
    return "request_failed"


def str_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Twilio + ElevenLabs R02 read-only inventory.")
    parser.add_argument("--sanitized-output", type=Path, required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    twilio_account_sid = getpass.getpass("Ingresa el Account SID de Twilio: ")
    twilio_auth_token = getpass.getpass("Ingresa el Auth Token de Twilio: ")
    elevenlabs_api_key = getpass.getpass(
        "Ingresa la API key de ElevenLabs para inventario solo lectura: "
    )
    sanitized = run_inventory(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=UrllibTwilioReadonlyClient(),
        elevenlabs_client=UrllibElevenLabsReadonlyClient(),
        sanitized_output=args.sanitized_output,
    )
    print(
        "TWILIO_ELEVENLABS_R02_READONLY_INVENTORY_COMPLETE "
        f"twilio_numbers_count={sanitized['twilio']['numbers_count']} "
        f"elevenlabs_agents_count={sanitized['elevenlabs']['agents_count']} "
        f"elevenlabs_phone_numbers_count={sanitized['elevenlabs']['phone_numbers_count']} "
        f"reconciliation_result={sanitized['reconciliation']['result']} "
        "methods=GET_ONLY secrets_printed=false mutations=false calls=false"
    )
    return 0
