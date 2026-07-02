from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol


BASE_URL = "https://api.elevenlabs.io/v1"
OUTBOUND_CALL_PATH = "/convai/sip-trunk/outbound-call"
RUNTIME_REFS_PATH = Path(".local") / "provider-provisioning-private" / "provider-runtime-refs.private.json"
PRIVATE_ROOT = Path(".local") / "first-call-private"
SPANISH_VALIDATION_PRIVATE_ROOT = Path(".local") / "spanish-validation-private"
DEFAULT_PRIVATE_RESULT_PATH = PRIVATE_ROOT / "provider-auto-11-first-call.private.json"
DEFAULT_GUARD_PATH = PRIVATE_ROOT / "provider-auto-11-one-call.guard.json"

PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")
CONVERSATION_ID_RE = re.compile(r"\bconv_[A-Za-z0-9]{8,}\b")
SIP_CALL_ID_RE = re.compile(r"\b(?:sip|call)_[A-Za-z0-9]{8,}\b")


class FirstCallPolicyError(ValueError):
    pass


class FirstCallHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status = status


class FirstCallHttpClient(Protocol):
    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any]) -> Any:
        ...


class UrllibFirstCallHttpClient:
    def __init__(self, base_url: str = BASE_URL, timeout_seconds: int = 90) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any]) -> Any:
        validate_provider_request(method, path)
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            data=body,
            headers={
                "xi-api-key": api_key,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise FirstCallHttpError(exc.code, safe_http_error(exc)) from exc
        except urllib.error.URLError as exc:
            raise FirstCallHttpError(None, redact_string(str(exc.reason))) from exc
        if not raw.strip():
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise FirstCallHttpError(None, "non_json_response") from exc


@dataclass(frozen=True)
class FirstCallResult:
    provider_egress_approval_received: bool
    first_call_approval_received: bool
    test_number_authorization_confirmed: bool
    recording_disabled_confirmed: bool
    call_attempted: bool
    outbound_call_endpoint_called_count: int
    call_request_accepted: bool
    provider_response_status_class: str
    conversation_id_present: bool
    sip_call_id_present: bool
    blocker: str | None
    private_result_path: Path
    sanitized_summary: dict[str, Any]


def validate_provider_request(method: str, path: str) -> None:
    normalized_method = method.upper()
    lower_path = path.lower()
    denied_markers = (
        "batch",
        "campaign",
        "twilio",
        "exotel",
        "whatsapp",
        "delete",
        "retry",
        "bulk",
    )
    if any(marker in lower_path for marker in denied_markers):
        raise FirstCallPolicyError("Provider path is outside the one-call SIP sandbox")
    if (normalized_method, path) != ("POST", OUTBOUND_CALL_PATH):
        raise FirstCallPolicyError(f"Provider request is not allowlisted: {normalized_method} {path}")


def ensure_private_first_call_path(path: Path) -> Path:
    normalized = Path(path)
    allowed_roots = (PRIVATE_ROOT.parts, SPANISH_VALIDATION_PRIVATE_ROOT.parts)
    if not any(
        len(normalized.parts) >= len(expected)
        and tuple(normalized.parts[: len(expected)]) == expected
        for expected in allowed_roots
    ):
        raise FirstCallPolicyError(
            "Private first-call output must stay under .local/first-call-private "
            "or .local/spanish-validation-private"
        )
    return normalized


def ensure_runtime_refs_path(path: Path) -> Path:
    normalized = Path(path)
    expected = (".local", "provider-provisioning-private")
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[: len(expected)]) != expected:
        raise FirstCallPolicyError("Runtime refs input must stay under .local/provider-provisioning-private")
    return normalized


def load_runtime_refs(path: Path = RUNTIME_REFS_PATH) -> dict[str, str]:
    target = ensure_runtime_refs_path(path)
    payload = json.loads(target.read_text(encoding="utf-8-sig"))
    agent_id = first_string(payload, ("agent_id", "agentId"))
    phone_number_id = first_string(payload, ("phone_number_id", "phoneNumberId", "agent_phone_number_id"))
    selected_ddi = first_string(payload, ("selected_ddi", "selectedDdi", "phone_number", "phoneNumber"))
    association_status = str(payload.get("association_status") or "")
    if not agent_id:
        raise FirstCallPolicyError("Runtime refs missing agent id")
    if not phone_number_id:
        raise FirstCallPolicyError("Runtime refs missing phone number id")
    if not selected_ddi:
        raise FirstCallPolicyError("Runtime refs missing selected DDI")
    if not ("associated" in association_status.lower() and "true" in association_status.lower()):
        raise FirstCallPolicyError("Runtime refs do not confirm agent-phone association")
    return {
        "agent_id": agent_id,
        "phone_number_id": phone_number_id,
        "selected_ddi": selected_ddi,
        "association_status": association_status,
    }


def build_outbound_call_payload(
    *,
    agent_id: str,
    phone_number_id: str,
    destination_number: str,
) -> dict[str, Any]:
    return {
        "agent_id": agent_id,
        "agent_phone_number_id": phone_number_id,
        "to_number": destination_number,
    }


def run_first_controlled_call(
    *,
    api_key: str,
    destination_number: str,
    client: FirstCallHttpClient,
    approved_provider_egress: bool,
    approved_first_controlled_call: bool,
    confirmed_authorized_number: bool,
    recording_policy: str,
    runtime_refs_path: Path = RUNTIME_REFS_PATH,
    private_result_path: Path = DEFAULT_PRIVATE_RESULT_PATH,
    sanitized_output: Path | None = None,
    guard_path: Path = DEFAULT_GUARD_PATH,
    call_label: str = "CEDCO D02 first controlled call",
    max_calls: int = 1,
) -> FirstCallResult:
    private_path = ensure_private_first_call_path(private_result_path)
    guard = ensure_private_first_call_path(guard_path)
    private_path.parent.mkdir(parents=True, exist_ok=True)
    blocker = first_blocker(
        api_key=api_key,
        destination_number=destination_number,
        approved_provider_egress=approved_provider_egress,
        approved_first_controlled_call=approved_first_controlled_call,
        confirmed_authorized_number=confirmed_authorized_number,
        recording_policy=recording_policy,
        max_calls=max_calls,
        guard_path=guard,
    )
    if blocker:
        return write_result(
            private_result_path=private_path,
            sanitized_output=sanitized_output,
            provider_egress_approval_received=approved_provider_egress,
            first_call_approval_received=approved_first_controlled_call,
            test_number_authorization_confirmed=confirmed_authorized_number,
            recording_disabled_confirmed=is_recording_disabled(recording_policy),
            call_attempted=False,
            outbound_call_endpoint_called_count=0,
            call_request_accepted=False,
            provider_response_status_class="not_attempted",
            response=None,
            blocker=blocker,
            private_payload={
                "generated_at": utc_now(),
                "blocker": blocker,
                "api_key_stored": False,
                "destination_number_stored_private_only": bool(destination_number.strip()),
                "outbound_call_endpoint_called_count": 0,
            },
        )

    runtime_refs = load_runtime_refs(runtime_refs_path)
    destination = destination_number.strip()
    if not PHONE_RE.fullmatch(destination):
        return write_result(
            private_result_path=private_path,
            sanitized_output=sanitized_output,
            provider_egress_approval_received=True,
            first_call_approval_received=True,
            test_number_authorization_confirmed=True,
            recording_disabled_confirmed=True,
            call_attempted=False,
            outbound_call_endpoint_called_count=0,
            call_request_accepted=False,
            provider_response_status_class="not_attempted",
            response=None,
            blocker="destination_number_not_e164",
            private_payload={
                "generated_at": utc_now(),
                "blocker": "destination_number_not_e164",
                "api_key_stored": False,
                "destination_number": destination,
                "outbound_call_endpoint_called_count": 0,
            },
        )

    payload = build_outbound_call_payload(
        agent_id=runtime_refs["agent_id"],
        phone_number_id=runtime_refs["phone_number_id"],
        destination_number=destination,
    )
    write_guard_file(guard, call_label)
    try:
        response = client.request_json("POST", OUTBOUND_CALL_PATH, api_key, payload)
        accepted = bool(isinstance(response, dict) and response.get("success") is True)
        status_class = "2xx"
        blocker = None if accepted else "provider_request_not_accepted"
    except FirstCallHttpError as exc:
        response = {"error": safe_error_category(exc)}
        accepted = False
        status_class = http_status_class(exc.status)
        blocker = safe_error_category(exc)

    return write_result(
        private_result_path=private_path,
        sanitized_output=sanitized_output,
        provider_egress_approval_received=True,
        first_call_approval_received=True,
        test_number_authorization_confirmed=True,
        recording_disabled_confirmed=True,
        call_attempted=True,
        outbound_call_endpoint_called_count=1,
        call_request_accepted=accepted,
        provider_response_status_class=status_class,
        response=response,
        blocker=blocker,
        private_payload={
            "generated_at": utc_now(),
            "call_label": call_label,
            "api_key_stored": False,
            "destination_number": destination,
            "runtime_refs": runtime_refs,
            "request_payload": payload,
            "response": response,
            "blocker": blocker,
            "outbound_call_endpoint_called_count": 1,
            "recording_policy": "no_recording",
            "webhook_used": False,
            "handoff": "manual_pending",
            "auto_retry": False,
        },
    )


def first_blocker(
    *,
    api_key: str,
    destination_number: str,
    approved_provider_egress: bool,
    approved_first_controlled_call: bool,
    confirmed_authorized_number: bool,
    recording_policy: str,
    max_calls: int,
    guard_path: Path,
) -> str | None:
    if not approved_provider_egress:
        return "provider_egress_approval_not_received"
    if not approved_first_controlled_call:
        return "first_call_approval_not_received"
    if not confirmed_authorized_number:
        return "test_number_authorization_not_confirmed"
    if not is_recording_disabled(recording_policy):
        return "recording_policy_not_disabled"
    if max_calls != 1:
        return "max_calls_must_equal_one"
    if not api_key.strip():
        return "new_api_key_missing"
    if not destination_number.strip():
        return "destination_number_missing"
    if guard_path.exists():
        return "one_call_guard_already_used"
    return None


def is_recording_disabled(recording_policy: str) -> bool:
    return recording_policy.strip().lower().replace("_", "-") in {"no-recording", "recording-disabled"}


def write_guard_file(path: Path, call_label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "generated_at": utc_now(),
                "call_label": call_label,
                "one_call_guard_used": True,
                "destination_number_stored": False,
                "provider_ids_stored": False,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def write_result(
    *,
    private_result_path: Path,
    sanitized_output: Path | None,
    provider_egress_approval_received: bool,
    first_call_approval_received: bool,
    test_number_authorization_confirmed: bool,
    recording_disabled_confirmed: bool,
    call_attempted: bool,
    outbound_call_endpoint_called_count: int,
    call_request_accepted: bool,
    provider_response_status_class: str,
    response: Any,
    blocker: str | None,
    private_payload: dict[str, Any],
) -> FirstCallResult:
    private_result_path.parent.mkdir(parents=True, exist_ok=True)
    private_result_path.write_text(json.dumps(private_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sanitized = {
        "generated_at": utc_now(),
        "provider_egress_approval_received": provider_egress_approval_received,
        "first_call_approval_received": first_call_approval_received,
        "test_number_authorization_confirmed": test_number_authorization_confirmed,
        "recording_disabled_confirmed": recording_disabled_confirmed,
        "call_attempted": call_attempted,
        "request_sent": outbound_call_endpoint_called_count == 1,
        "call_request_accepted": call_request_accepted,
        "provider_accepted": call_request_accepted,
        "provider_response_status_class": provider_response_status_class,
        "conversation_id_present": id_present(response, "conversation_id", CONVERSATION_ID_RE),
        "sip_call_id_present": id_present(response, "sip_call_id", SIP_CALL_ID_RE),
        "outbound_call_endpoint_called_count": outbound_call_endpoint_called_count,
        "outbound_call_called_once": outbound_call_endpoint_called_count == 1,
        "spanish_validation_call": "spanish validation" in str(private_payload.get("call_label", "")).lower(),
        "blocker": blocker,
        "safety": {
            "api_key_stored": False,
            "api_key_printed": False,
            "destination_number_exposed": False,
            "selected_ddi_exposed": False,
            "agent_id_exposed": False,
            "phone_number_id_exposed": False,
            "sip_password_exposed": False,
            "env_file_created": False,
            "batch_calling": False,
            "campaign_start": False,
            "webhook_used": False,
            "recording_enabled": False,
            "live_calls_general_enabled": False,
            "sanitized_values_only": True,
        },
    }
    if sanitized_output:
        sanitized_output.parent.mkdir(parents=True, exist_ok=True)
        sanitized_output.write_text(json.dumps(sanitized, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return FirstCallResult(
        provider_egress_approval_received=provider_egress_approval_received,
        first_call_approval_received=first_call_approval_received,
        test_number_authorization_confirmed=test_number_authorization_confirmed,
        recording_disabled_confirmed=recording_disabled_confirmed,
        call_attempted=call_attempted,
        outbound_call_endpoint_called_count=outbound_call_endpoint_called_count,
        call_request_accepted=call_request_accepted,
        provider_response_status_class=provider_response_status_class,
        conversation_id_present=sanitized["conversation_id_present"],
        sip_call_id_present=sanitized["sip_call_id_present"],
        blocker=blocker,
        private_result_path=private_result_path,
        sanitized_summary=sanitized,
    )


def id_present(response: Any, key: str, pattern: re.Pattern[str]) -> bool:
    if isinstance(response, dict):
        value = response.get(key)
        return isinstance(value, str) and bool(pattern.search(value))
    return False


def first_string(mapping: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def redact_string(value: str) -> str:
    redacted = PHONE_RE.sub("PHONE_REDACTED", value)
    redacted = AGENT_ID_RE.sub("AGENT_ID_REDACTED", redacted)
    redacted = PHONE_ID_RE.sub("PHONE_NUMBER_ID_REDACTED", redacted)
    redacted = CONVERSATION_ID_RE.sub("CONVERSATION_ID_REDACTED", redacted)
    return SIP_CALL_ID_RE.sub("SIP_CALL_ID_REDACTED", redacted)


def safe_http_error(exc: urllib.error.HTTPError) -> str:
    return redact_string(exc.reason or "http_error")


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, FirstCallHttpError):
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
    parser = argparse.ArgumentParser(description="Execute exactly one approved ElevenLabs first controlled call.")
    parser.add_argument("--approved-provider-egress", action="store_true")
    parser.add_argument("--approved-first-controlled-call", action="store_true")
    parser.add_argument("--confirmed-authorized-number", action="store_true")
    parser.add_argument("--recording-policy", default="no-recording")
    parser.add_argument("--runtime-refs-path", type=Path, default=RUNTIME_REFS_PATH)
    parser.add_argument("--private-result-path", type=Path, default=DEFAULT_PRIVATE_RESULT_PATH)
    parser.add_argument("--guard-path", type=Path, default=DEFAULT_GUARD_PATH)
    parser.add_argument("--sanitized-output", type=Path)
    parser.add_argument("--call-label", default="CEDCO D02 first controlled call")
    parser.add_argument("--max-calls", type=int, default=1)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    api_key = getpass.getpass("Ingresa la nueva API key de ElevenLabs: ")
    destination_number = getpass.getpass(
        "Ingresa el numero destino autorizado en formato E.164: "
    )
    result = run_first_controlled_call(
        api_key=api_key,
        destination_number=destination_number,
        client=UrllibFirstCallHttpClient(),
        approved_provider_egress=args.approved_provider_egress,
        approved_first_controlled_call=args.approved_first_controlled_call,
        confirmed_authorized_number=args.confirmed_authorized_number,
        recording_policy=args.recording_policy,
        runtime_refs_path=args.runtime_refs_path,
        private_result_path=args.private_result_path,
        sanitized_output=args.sanitized_output,
        guard_path=args.guard_path,
        call_label=args.call_label,
        max_calls=args.max_calls,
    )
    print(
        "ELEVENLABS_FIRST_CONTROLLED_CALL_RESULT "
        f"call_attempted={str(result.call_attempted).lower()} "
        f"accepted={str(result.call_request_accepted).lower()} "
        f"status_class={result.provider_response_status_class} "
        f"conversation_id_present={str(result.conversation_id_present).lower()} "
        f"sip_call_id_present={str(result.sip_call_id_present).lower()} "
        f"endpoint_call_count={result.outbound_call_endpoint_called_count} "
        f"blocker={result.blocker or 'none'}"
    )
    return 0 if result.call_attempted and result.blocker is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
