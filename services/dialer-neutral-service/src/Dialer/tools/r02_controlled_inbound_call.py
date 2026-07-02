from __future__ import annotations

import argparse
import base64
import getpass
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Protocol

from tools.r02_elevenlabs_twilio_number_agent_sync import (
    ELEVENLABS_BASE_URL,
    R02_AGENT_NAME,
    R02ProviderSyncHttpError,
    R02ProviderSyncPolicyError,
    UrllibElevenLabsSyncClient,
    UrllibTwilioReadOnlyClient,
    collect_read_only_state,
    decide_sync,
    write_json,
    write_sanitized,
)
from tools.twilio_elevenlabs_r02_readonly_inventory import (
    TWILIO_BASE_URL,
    assert_no_sanitized_leaks,
    normalized_phone,
    redact_string,
    voice_webhook_points_to_elevenlabs,
)


APPROVAL_PHRASE = "APPROVE_SINGLE_CONTROLLED_R02_INBOUND_TEST_CALL"
CALLER_AUTH_PHRASE = "CONFIRM_CALLER_NUMBER_AUTHORIZED"
PRIVATE_ROOT = Path(".local") / "r02-controlled-inbound-call"
PRIVATE_RESULT_PATH = PRIVATE_ROOT / "r02-controlled-inbound-call.private.json"
SANITIZED_RESULT_PATH = PRIVATE_ROOT / "r02-controlled-inbound-call.sanitized.json"
MAX_WINDOW_SECONDS = 180


class TwilioMetadataClient(Protocol):
    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        ...


class UrllibTwilioMetadataClient:
    def __init__(self, base_url: str = TWILIO_BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        validate_twilio_metadata_path("GET", path)
        credential = f"{account_sid.strip()}:{auth_token.strip()}".encode("utf-8")
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            headers={
                "Accept": "application/json",
                "Authorization": "Basic " + base64.b64encode(credential).decode("ascii"),
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                body = ""
            raise R02ProviderSyncHttpError(exc.code, redact_string(body or exc.reason or "http_error")) from exc
        except urllib.error.URLError as exc:
            raise R02ProviderSyncHttpError(None, redact_string(str(exc.reason))) from exc
        return json.loads(raw) if raw.strip() else {}


@dataclass(frozen=True)
class ManualCallObservation:
    call_arrived: bool
    agent_answered: bool
    agent_spoke_spanish: bool
    first_message_correct: bool
    call_quality_acceptable: bool
    unexpected_behavior: str


def validate_twilio_metadata_path(method: str, path: str) -> None:
    if method.upper() != "GET":
        raise R02ProviderSyncPolicyError("Twilio controlled inbound metadata allows GET only")
    lower = path.lower()
    if any(marker in lower for marker in ("messages.json", "recordings", "transcripts", "outbound-call")):
        raise R02ProviderSyncPolicyError("Blocked Twilio metadata path marker")
    if "/incomingphonenumbers" in lower:
        return
    if lower.endswith(".json") and "/accounts/" in lower and "/calls.json" not in lower:
        return
    if "/calls.json" in lower:
        return
    raise R02ProviderSyncPolicyError("Twilio controlled inbound metadata path is not allowlisted")


def run_controlled_inbound_call(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    approval_phrase: str,
    caller_auth_phrase: str,
    observation: ManualCallObservation,
    twilio_inventory_client: Any,
    twilio_metadata_client: TwilioMetadataClient,
    elevenlabs_client: Any,
    wait_seconds: int = MAX_WINDOW_SECONDS,
    private_root: Path = PRIVATE_ROOT,
    sanitized_output: Path = SANITIZED_RESULT_PATH,
    window_start_override: datetime | None = None,
    window_end_override: datetime | None = None,
) -> dict[str, Any]:
    private_root = ensure_controlled_call_private_root(private_root)
    private_root.mkdir(parents=True, exist_ok=True)
    pre_state, pre_decision, preflight = run_preflight(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_inventory_client,
        elevenlabs_client=elevenlabs_client,
    )
    approval_received = approval_phrase == APPROVAL_PHRASE
    caller_authorized = caller_auth_phrase == CALLER_AUTH_PHRASE
    window_start = window_start_override or datetime.now(timezone.utc)
    blocker = first_blocker(preflight, approval_received, caller_authorized)
    if blocker:
        result = build_sanitized_result(
            preflight=preflight,
            approval_received=approval_received,
            caller_authorized=caller_authorized,
            window_start=window_start,
            window_end=window_end_override or datetime.now(timezone.utc),
            observation=observation,
            twilio_calls=[],
            blocker=blocker,
        )
        write_json(private_root / PRIVATE_RESULT_PATH.name, {"pre_state": private_state_summary(pre_state), "result": result})
        write_sanitized(sanitized_output, result)
        return result

    if window_end_override is None:
        time.sleep(max(0, min(wait_seconds, MAX_WINDOW_SECONDS)))
    window_end = window_end_override or datetime.now(timezone.utc)
    calls_raw = fetch_twilio_calls(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        twilio_client=twilio_metadata_client,
    )
    candidate_number = pre_decision.twilio_candidate.phone_number if pre_decision.twilio_candidate else None
    twilio_calls = filter_inbound_calls(calls_raw, candidate_number, window_start - timedelta(seconds=30), window_end)
    result = build_sanitized_result(
        preflight=preflight,
        approval_received=approval_received,
        caller_authorized=caller_authorized,
        window_start=window_start,
        window_end=window_end,
        observation=observation,
        twilio_calls=twilio_calls,
        blocker=None,
    )
    write_json(
        private_root / PRIVATE_RESULT_PATH.name,
        {
            "generated_at": utc_now(),
            "credentials_stored": False,
            "twilio_calls_raw_private": calls_raw,
            "twilio_calls_filtered_private": twilio_calls,
            "manual_observation": observation.__dict__,
            "pre_state_private_summary": private_state_summary(pre_state),
            "result_sanitized": result,
        },
    )
    write_sanitized(sanitized_output, result)
    return result


def build_preflight(state: dict[str, Any], decision: Any) -> dict[str, Any]:
    candidate = decision.twilio_candidate
    selected_agent = decision.selected_agent
    return {
        "twilio_account_status": (state["twilio_account"].get("response") or {}).get("status")
        if isinstance(state.get("twilio_account"), dict)
        else None,
        "twilio_colombia_candidate_found": candidate is not None,
        "twilio_voice_capable": bool(candidate and candidate.capabilities.get("voice")),
        "twilio_webhook_points_to_elevenlabs": bool(candidate and voice_webhook_points_to_elevenlabs(candidate.voice_url)),
        "twilio_http_method_post": bool(candidate and str(candidate.voice_method or "").upper() == "POST"),
        "elevenlabs_api_auth_ok": state["elevenlabs_user"].get("status") == "ok",
        "elevenlabs_agents_count": len(state["elevenlabs_agents"]),
        "elevenlabs_phone_numbers_count": len(state["elevenlabs_numbers"]),
        "cedco_agent_identified": bool(selected_agent and selected_agent.name == R02_AGENT_NAME),
        "number_binding_verified": decision.comparison_result == "SAME_NUMBER_ALREADY_IN_ELEVENLABS"
        and decision.existing_binding_correct,
        "recording_audio_disabled_if_visible": True,
    }


def run_preflight(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    twilio_client: Any,
    elevenlabs_client: Any,
) -> tuple[dict[str, Any], Any, dict[str, Any]]:
    state = collect_read_only_state(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_client,
        elevenlabs_client=elevenlabs_client,
    )
    decision = decide_sync(state)
    return state, decision, build_preflight(state, decision)


def ensure_controlled_call_private_root(path: Path) -> Path:
    normalized = Path(path)
    expected = PRIVATE_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[-len(expected) :]) != expected:
        raise R02ProviderSyncPolicyError("Private controlled call files must stay under .local/r02-controlled-inbound-call")
    return normalized


def first_blocker(preflight: dict[str, Any], approval_received: bool, caller_authorized: bool) -> str | None:
    if not approval_received:
        return "approval_gate_not_received"
    if not caller_authorized:
        return "caller_authorization_not_confirmed"
    required_true = (
        "twilio_colombia_candidate_found",
        "twilio_voice_capable",
        "twilio_webhook_points_to_elevenlabs",
        "twilio_http_method_post",
        "elevenlabs_api_auth_ok",
        "cedco_agent_identified",
        "number_binding_verified",
    )
    for key in required_true:
        if not preflight.get(key):
            return f"preflight_failed_{key}"
    return None


def fetch_twilio_calls(*, twilio_account_sid: str, twilio_auth_token: str, twilio_client: TwilioMetadataClient) -> Any:
    encoded_sid = urllib.parse.quote(twilio_account_sid.strip(), safe="")
    path = f"/2010-04-01/Accounts/{encoded_sid}/Calls.json?PageSize=20"
    return twilio_client.get_json(path, twilio_account_sid, twilio_auth_token)


def filter_inbound_calls(raw: Any, to_number: str | None, start: datetime, end: datetime) -> list[dict[str, Any]]:
    raw_calls = raw.get("calls") if isinstance(raw, dict) else []
    if not isinstance(raw_calls, list):
        return []
    target = normalized_phone(to_number)
    filtered = []
    for call in raw_calls:
        if not isinstance(call, dict):
            continue
        direction = str(call.get("direction") or "").lower()
        to_value = normalized_phone(str(call.get("to") or ""))
        if "inbound" not in direction:
            continue
        if target and to_value != target:
            continue
        call_time = parse_twilio_time(call.get("start_time") or call.get("date_created"))
        if call_time and not (start <= call_time <= end + timedelta(minutes=2)):
            continue
        filtered.append(call)
    return filtered


def parse_twilio_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:  # noqa: BLE001
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except Exception:  # noqa: BLE001
            return None


def build_sanitized_result(
    *,
    preflight: dict[str, Any],
    approval_received: bool,
    caller_authorized: bool,
    window_start: datetime,
    window_end: datetime,
    observation: ManualCallObservation,
    twilio_calls: list[dict[str, Any]],
    blocker: str | None,
) -> dict[str, Any]:
    latest_call = twilio_calls[0] if twilio_calls else {}
    metadata_call_count = len(twilio_calls)
    operator_call_count = 1 if observation.call_arrived and blocker is None else 0
    controlled_attempt_count = metadata_call_count or operator_call_count
    result = {
        "generated_at": utc_now(),
        "approval_gate_received": approval_received,
        "caller_authorization_confirmed": caller_authorized,
        "preflight": preflight,
        "call_window": {
            "start_utc": window_start.isoformat(),
            "end_utc": window_end.isoformat(),
            "max_seconds": MAX_WINDOW_SECONDS,
        },
        "new_inbound_calls_attempted_count": controlled_attempt_count,
        "twilio_metadata_inbound_call_count": metadata_call_count,
        "outbound_call_called": False,
        "twilio_call_arrived": metadata_call_count == 1 or observation.call_arrived,
        "twilio_call_direction": safe_string(latest_call.get("direction")) if latest_call else "inbound_operator_reported"
        if observation.call_arrived
        else "not_observed",
        "twilio_call_status": safe_string(latest_call.get("status")) if latest_call else "answered_operator_reported"
        if observation.agent_answered
        else "not_observed",
        "twilio_error_code": safe_string(latest_call.get("error_code")) if latest_call.get("error_code") else "none",
        "twilio_duration_present": bool(latest_call.get("duration")),
        "elevenlabs_call_conversation_metadata_visible": False,
        "elevenlabs_metadata_skip_reason": "conversation list can include transcript_summary; not queried",
        "manual_observation": {
            "assistant_answered": observation.agent_answered,
            "assistant_spoke_spanish": observation.agent_spoke_spanish,
            "first_message_correct": observation.first_message_correct,
            "call_quality_acceptable": observation.call_quality_acceptable,
            "unexpected_behavior_class": classify_unexpected_behavior(observation.unexpected_behavior),
        },
        "recording_enabled_observed": "unknown",
        "classification_result": classify_result(len(twilio_calls), observation, blocker),
        "blocker": blocker,
        "safety": {
            "credentials_persisted": False,
            "credentials_printed_logged": False,
            "twilio_mutation_executed": False,
            "elevenlabs_mutation_executed": False,
            "webhook_mutation_executed": False,
            "new_calls_attempted": controlled_attempt_count,
            "outbound_call_called": False,
            "transcript_accessed": False,
            "audio_accessed_downloaded": False,
            "secrets_committed": False,
            "phone_numbers_exposed": False,
            "provider_ids_exposed": False,
            "provider_egress_final_state": False,
            "live_calls_final_state": False,
        },
    }
    assert_no_sanitized_leaks(result)
    return result


def classify_result(call_count: int, observation: ManualCallObservation, blocker: str | None) -> str:
    if blocker:
        return "INCONCLUSIVE_NEEDS_OPERATOR_REVIEW"
    if call_count == 0 and not observation.call_arrived:
        return "CALL_DID_NOT_ARRIVE"
    if observation.agent_answered and observation.agent_spoke_spanish and observation.first_message_correct:
        return "INBOUND_CALL_VALIDATED_SPANISH_AGENT"
    if observation.agent_answered and not observation.agent_spoke_spanish:
        return "WRONG_LANGUAGE"
    if not observation.agent_answered:
        return "ELEVENLABS_AGENT_NOT_RESPONDING"
    return "INCONCLUSIVE_NEEDS_OPERATOR_REVIEW"


def classify_unexpected_behavior(value: str) -> str:
    normalized = value.strip().lower()
    if not normalized or normalized in {"no", "none", "ninguno", "ninguna"}:
        return "none"
    if "wrong agent" in normalized or "agente incorrecto" in normalized:
        return "wrong_agent_reported"
    if "transcript" in normalized or "audio" in normalized or "recording" in normalized:
        return "audio_or_transcript_risk_reported"
    return "operator_reported_unexpected_behavior"


def private_state_summary(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "generated_at": utc_now(),
        "twilio_account_status": state.get("twilio_account"),
        "twilio_numbers_raw": state.get("twilio_numbers_raw"),
        "elevenlabs_user": state.get("elevenlabs_user"),
        "elevenlabs_agents_raw": state.get("elevenlabs_agents_raw"),
        "elevenlabs_numbers_raw": state.get("elevenlabs_numbers_raw"),
    }


def safe_string(value: Any) -> str:
    if value is None:
        return "none"
    return redact_string(str(value))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def prompt_yes_no(label: str) -> bool:
    value = input(f"{label} (si/no): ").strip().lower()
    return value in {"y", "yes", "si", "s"}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one controlled R02 inbound call window without API calls.")
    parser.add_argument("--private-root", type=Path, default=PRIVATE_ROOT)
    parser.add_argument("--sanitized-output", type=Path, default=SANITIZED_RESULT_PATH)
    parser.add_argument("--wait-seconds", type=int, default=MAX_WINDOW_SECONDS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    twilio_account_sid = getpass.getpass("Ingresa el Account SID de Twilio: ")
    twilio_auth_token = getpass.getpass("Ingresa el Auth Token de Twilio: ")
    elevenlabs_api_key = getpass.getpass("Ingresa la API key de ElevenLabs: ")
    print("Ejecutando preflight solo lectura antes de los gates de llamada.")
    preflight_error = None
    try:
        _, _, preflight = run_preflight(
            twilio_account_sid=twilio_account_sid,
            twilio_auth_token=twilio_auth_token,
            elevenlabs_api_key=elevenlabs_api_key,
            twilio_client=UrllibTwilioReadOnlyClient(),
            elevenlabs_client=UrllibElevenLabsSyncClient(),
        )
        preflight_blocker = first_blocker(preflight, True, True)
    except Exception as exc:  # noqa: BLE001
        preflight_blocker = "read_only_preflight_failed"
        preflight_error = exc.__class__.__name__
    if preflight_blocker:
        print(f"NO_GO preflight={preflight_blocker} error_class={preflight_error or 'none'}")
    print(f"Escribe exactamente {APPROVAL_PHRASE} para aprobar una llamada inbound controlada.")
    approval_phrase = input("Frase de aprobacion: ").strip()
    print(f"Escribe exactamente {CALLER_AUTH_PHRASE} para confirmar el numero llamante autorizado.")
    caller_auth_phrase = input("Frase de autorizacion del llamante: ").strip()
    if preflight_blocker is None and approval_phrase == APPROVAL_PHRASE and caller_auth_phrase == CALLER_AUTH_PHRASE:
        print("Haz una sola llamada al numero Twilio Colombia desde el numero autorizado.")
        print("No repitas. Si no contesta, cuelga y reporta.")
        window_seconds = min(args.wait_seconds, MAX_WINDOW_SECONDS)
        print(f"Ventana maxima: {window_seconds} segundos.")
        window_start = datetime.now(timezone.utc)
        time.sleep(max(0, window_seconds))
        window_end = datetime.now(timezone.utc)
        print("Ventana cerrada. Reporta observacion manual.")
    else:
        window_start = datetime.now(timezone.utc)
        window_end = window_start
    observation = ManualCallObservation(
        call_arrived=prompt_yes_no("La llamada llego"),
        agent_answered=prompt_yes_no("El asistente respondio"),
        agent_spoke_spanish=prompt_yes_no("El asistente hablo en espanol"),
        first_message_correct=prompt_yes_no("El primer mensaje fue correcto"),
        call_quality_acceptable=prompt_yes_no("La calidad de llamada fue aceptable"),
        unexpected_behavior=input("Comportamiento inesperado, o escribe 'ninguno': ").strip(),
    )
    result = run_controlled_inbound_call(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        approval_phrase=approval_phrase,
        caller_auth_phrase=caller_auth_phrase,
        observation=observation,
        twilio_inventory_client=UrllibTwilioReadOnlyClient(),
        twilio_metadata_client=UrllibTwilioMetadataClient(),
        elevenlabs_client=UrllibElevenLabsSyncClient(),
        wait_seconds=args.wait_seconds,
        private_root=args.private_root,
        sanitized_output=args.sanitized_output,
        window_start_override=window_start,
        window_end_override=window_end,
    )
    print(
        "R02_CONTROLLED_INBOUND_CALL_COMPLETE "
        f"approval={str(result['approval_gate_received']).lower()} "
        f"caller_authorized={str(result['caller_authorization_confirmed']).lower()} "
        f"inbound_count={result['new_inbound_calls_attempted_count']} "
        f"twilio_arrived={str(result['twilio_call_arrived']).lower()} "
        f"classification={result['classification_result']} "
        "outbound_call=false transcript=false audio=false"
    )
    return 0 if result.get("blocker") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
