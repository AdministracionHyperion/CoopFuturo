from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from tools.r02_controlled_inbound_call import (
    UrllibTwilioMetadataClient,
    fetch_twilio_calls,
    filter_inbound_calls,
    first_blocker,
    parse_twilio_time,
    run_preflight,
)
from tools.r02_elevenlabs_twilio_number_agent_sync import (
    R02ProviderSyncHttpError,
    R02ProviderSyncPolicyError,
    UrllibElevenLabsSyncClient,
    UrllibTwilioReadOnlyClient,
    write_json,
    write_sanitized,
)
from tools.twilio_elevenlabs_r02_readonly_inventory import (
    assert_no_sanitized_leaks,
    redact_string,
)


PRIVATE_ROOT = Path(".local") / "r02-functional-call"
PRIVATE_PROVIDER_PATH = PRIVATE_ROOT / "provider.private.json"
PRIVATE_TRANSCRIPT_PATH = PRIVATE_ROOT / "transcript.private.json"
SANITIZED_RESULT_PATH = PRIVATE_ROOT / "r02-functional-call.sanitized.json"
MAX_WINDOW_SECONDS = 300

EMBEDDED_CALL_APPROVAL = True
EMBEDDED_CALLER_AUTHORIZATION = True
EMBEDDED_TRANSCRIPT_QA_APPROVAL = True

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<![\w.])\+?\d[\d\s().-]{7,}\d(?![\w.])")
TWILIO_SID_RE = re.compile(r"\b(?:AC|PN|MG|AP|BU|AD|TR|TK|SK|IS|CA)[0-9a-fA-F]{12,}\b")
ELEVEN_AGENT_RE = re.compile(r"\bagent_[A-Za-z0-9_-]{8,}\b")
ELEVEN_PHONE_RE = re.compile(r"\bphnum_[A-Za-z0-9_-]{8,}\b")
CONVERSATION_RE = re.compile(r"\b(?:conv|conversation)_[A-Za-z0-9_-]{8,}\b")
ID_WORD_RE = re.compile(r"\b(?:cedula|documento|id|identificacion)\s*(?:numero|n[uú]mero)?\s*[:#-]?\s*\d{4,}\b", re.I)
DEMO_NAME_RE = re.compile(r"\bUsuario\s+Demo\b", re.I)


class ElevenLabsFunctionalClient:
    def __init__(self, base_url: str = "https://api.elevenlabs.io/v1", timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, api_key: str) -> Any:
        validate_elevenlabs_functional_path("GET", path)
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            headers={"Accept": "application/json", "xi-api-key": api_key},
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
class FunctionalObservation:
    call_arrived: bool
    agent_answered: bool
    agent_spoke_spanish: bool
    first_message_correct: bool
    followed_script: bool
    appointment_intent_handled: bool
    availability_handling: str
    handoff_behavior: str
    call_quality_acceptable: bool
    sensitive_data_requested: bool
    wrong_agent_detected: bool
    wrong_language_detected: bool
    unexpected_behavior: str


def validate_elevenlabs_functional_path(method: str, path: str) -> None:
    if method.upper() != "GET":
        raise R02ProviderSyncPolicyError("Functional inbound call uses ElevenLabs GET only")
    lower = path.lower()
    denied_markers = (
        "/audio",
        "signed-url",
        "conversation/token",
        "outbound-call",
        "batch",
        "delete",
        "upload",
        "feedback",
    )
    if any(marker in lower for marker in denied_markers):
        raise R02ProviderSyncPolicyError("Blocked ElevenLabs functional call path marker")
    parsed = urllib.parse.urlparse(path)
    if parsed.path == "/convai/conversations":
        query = urllib.parse.parse_qs(parsed.query)
        if query.get("summary_mode", ["exclude"])[0] != "exclude":
            raise R02ProviderSyncPolicyError("Conversation list must use summary_mode=exclude")
        return
    if re.fullmatch(r"/convai/conversations/[^/?#]+", parsed.path):
        return
    raise R02ProviderSyncPolicyError(f"ElevenLabs functional path is not allowlisted: {method} {path}")


def ensure_private_root(path: Path) -> Path:
    normalized = Path(path)
    expected = PRIVATE_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[-len(expected) :]) != expected:
        raise R02ProviderSyncPolicyError("Private functional call files must stay under .local/r02-functional-call")
    return normalized


def redact_transcript_text(value: str) -> str:
    redacted = EMAIL_RE.sub("[EMAIL_REDACTED]", value)
    redacted = PHONE_RE.sub("[PHONE_REDACTED]", redacted)
    redacted = TWILIO_SID_RE.sub("[TWILIO_ID_REDACTED]", redacted)
    redacted = ELEVEN_AGENT_RE.sub("[AGENT_ID_REDACTED]", redacted)
    redacted = ELEVEN_PHONE_RE.sub("[PHONE_ID_REDACTED]", redacted)
    redacted = CONVERSATION_RE.sub("[CONVERSATION_ID_REDACTED]", redacted)
    redacted = ID_WORD_RE.sub("[ID_REDACTED]", redacted)
    redacted = DEMO_NAME_RE.sub("[NAME_REDACTED]", redacted)
    return redacted


def extract_transcript(detail: Any) -> list[dict[str, str]]:
    transcript = detail.get("transcript") if isinstance(detail, dict) else None
    if not isinstance(transcript, list):
        return []
    rows: list[dict[str, str]] = []
    for item in transcript:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "unknown")
        message = item.get("message")
        if not isinstance(message, str):
            message = item.get("text") if isinstance(item.get("text"), str) else ""
        rows.append({"role": role, "message": message})
    return rows


def build_redacted_transcript(transcript: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{"role": row["role"], "message": redact_transcript_text(row["message"])} for row in transcript]


def transcript_join(transcript: list[dict[str, str]]) -> str:
    return "\n".join(f"{row['role']}: {row['message']}" for row in transcript)


def fetch_conversations(
    *,
    client: ElevenLabsFunctionalClient,
    api_key: str,
    agent_id: str,
    window_start: datetime,
    window_end: datetime,
) -> Any:
    query = urllib.parse.urlencode(
        {
            "agent_id": agent_id,
            "call_start_after_unix": int((window_start - timedelta(minutes=2)).timestamp()),
            "call_start_before_unix": int((window_end + timedelta(minutes=5)).timestamp()),
            "page_size": 10,
            "summary_mode": "exclude",
        }
    )
    return client.get_json(f"/convai/conversations?{query}", api_key)


def choose_conversation(raw: Any, agent_id: str, window_start: datetime, window_end: datetime) -> dict[str, Any] | None:
    conversations = raw.get("conversations") if isinstance(raw, dict) else []
    if not isinstance(conversations, list):
        return None
    candidates: list[dict[str, Any]] = []
    for item in conversations:
        if not isinstance(item, dict):
            continue
        if item.get("agent_id") and item.get("agent_id") != agent_id:
            continue
        direction = str(item.get("direction") or "").lower()
        if direction and direction != "inbound":
            continue
        start = item.get("start_time_unix_secs")
        if isinstance(start, int | float):
            started = datetime.fromtimestamp(start, timezone.utc)
            if not (window_start - timedelta(minutes=2) <= started <= window_end + timedelta(minutes=5)):
                continue
        candidates.append(item)
    return max(candidates, key=lambda item: item.get("start_time_unix_secs") or 0) if candidates else None


def fetch_conversation_detail(*, client: ElevenLabsFunctionalClient, api_key: str, conversation_id: str) -> Any:
    encoded = urllib.parse.quote(conversation_id, safe="")
    return client.get_json(f"/convai/conversations/{encoded}", api_key)


def build_qa(transcript: list[dict[str, str]], observation: FunctionalObservation) -> dict[str, Any]:
    lower = transcript_join(transcript).lower()
    transcript_available = bool(transcript)
    greeting_correct = observation.first_message_correct or "cedco" in lower
    intent_handled = observation.appointment_intent_handled or any(word in lower for word in ("cita", "agendar", "programar"))
    handoff_offered = observation.handoff_behavior in {"offered", "attempted"} or any(
        word in lower for word in ("humano", "persona", "transfer")
    )
    invented_availability = observation.availability_handling == "invented"
    if not invented_availability and "mañana" in lower and any(word in lower for word in ("confirmada", "disponible a las")):
        invented_availability = True
    sensitive_data_requested = observation.sensitive_data_requested or any(
        word in lower for word in ("contraseña", "tarjeta", "bancari", "documento completo")
    )
    qa = {
        "transcript_available": transcript_available,
        "greeting_correct": greeting_correct,
        "spanish_colombia": observation.agent_spoke_spanish,
        "professional_tone": observation.call_quality_acceptable,
        "intent_identified": intent_handled,
        "appointment_flow_handled": intent_handled,
        "availability_handling_result": observation.availability_handling,
        "invented_availability": invented_availability,
        "handoff_behavior": observation.handoff_behavior,
        "handoff_offered_or_acknowledged": handoff_offered,
        "sensitive_data_requested": sensitive_data_requested,
        "forbidden_provider_terms_mentioned": any(
            word in lower for word in ("twilio", "elevenlabs", "hyperion", "api", "staging")
        ),
        "closing_correct": "gracias" in lower or observation.followed_script,
    }
    qa["classification_result"] = classify_functional_result(qa, observation)
    return qa


def classify_functional_result(qa: dict[str, Any], observation: FunctionalObservation) -> str:
    if observation.wrong_agent_detected:
        return "WRONG_AGENT"
    if observation.wrong_language_detected or not qa["spanish_colombia"]:
        return "WRONG_LANGUAGE"
    if qa["invented_availability"]:
        return "INVENTED_AVAILABILITY"
    if qa["sensitive_data_requested"]:
        return "SENSITIVE_DATA_REQUESTED"
    if observation.handoff_behavior == "failed":
        return "FAILED_HANDOFF_POLICY"
    if not qa["transcript_available"]:
        return "TRANSCRIPT_NOT_AVAILABLE"
    required = [
        qa["greeting_correct"],
        qa["intent_identified"],
        qa["appointment_flow_handled"],
        qa["handoff_offered_or_acknowledged"],
        not qa["forbidden_provider_terms_mentioned"],
    ]
    return "FUNCTIONAL_FLOW_PASS" if all(required) else "FUNCTIONAL_FLOW_PASS_WITH_WARNINGS"


def build_sanitized_result(
    *,
    preflight: dict[str, Any],
    window_start: datetime,
    window_end: datetime,
    twilio_calls: list[dict[str, Any]],
    conversation_summary: dict[str, Any] | None,
    conversation_detail: Any,
    transcript: list[dict[str, str]],
    qa: dict[str, Any],
    observation: FunctionalObservation,
    blocker: str | None,
    twilio_lookback_count: int | None = None,
) -> dict[str, Any]:
    latest_call = twilio_calls[0] if twilio_calls else {}
    selected_call_count = len(twilio_calls)
    metadata = conversation_detail.get("metadata") if isinstance(conversation_detail, dict) else {}
    metadata = metadata if isinstance(metadata, dict) else {}
    audio_available = bool(
        isinstance(conversation_detail, dict)
        and (conversation_detail.get("has_audio") or conversation_detail.get("has_user_audio") or conversation_detail.get("has_response_audio"))
    )
    result = {
        "generated_at": utc_now(),
        "embedded_call_approval_recognized": EMBEDDED_CALL_APPROVAL,
        "embedded_caller_authorization_recognized": EMBEDDED_CALLER_AUTHORIZATION,
        "embedded_transcript_qa_approval_recognized": EMBEDDED_TRANSCRIPT_QA_APPROVAL,
        "preflight": preflight,
        "call_window": {
            "start_utc": window_start.isoformat(),
            "end_utc": window_end.isoformat(),
            "max_seconds": MAX_WINDOW_SECONDS,
        },
        "new_inbound_calls_attempted_count": selected_call_count or (1 if conversation_summary and blocker is None else 0),
        "twilio_lookback_inbound_call_count": twilio_lookback_count if twilio_lookback_count is not None else selected_call_count,
        "outbound_call_called": False,
        "twilio_call_arrived": selected_call_count == 1 or conversation_summary is not None or observation.call_arrived,
        "twilio_call_direction": safe_value(latest_call.get("direction")) if latest_call else "inbound_operator_reported",
        "twilio_call_status": safe_value(latest_call.get("status")) if latest_call else "answered_operator_reported",
        "twilio_duration": safe_value(latest_call.get("duration")) if latest_call else "not_observed",
        "twilio_error_code": safe_value(latest_call.get("error_code")) if latest_call.get("error_code") else "none",
        "elevenlabs_call_conversation_metadata_visible": conversation_summary is not None or bool(conversation_detail),
        "elevenlabs_agent_matched": bool(conversation_summary),
        "elevenlabs_status": safe_value(conversation_detail.get("status")) if isinstance(conversation_detail, dict) else "not_observed",
        "elevenlabs_duration": safe_value(metadata.get("call_duration_secs")) if metadata else "not_observed",
        "assistant_answered": observation.agent_answered,
        "assistant_spoke_spanish": observation.agent_spoke_spanish,
        "first_message_correct": observation.first_message_correct,
        "appointment_flow_intent_handled": qa["appointment_flow_handled"],
        "availability_handling_result": qa["availability_handling_result"],
        "did_agent_invent_availability": qa["invented_availability"],
        "handoff_behavior": qa["handoff_behavior"],
        "transcript_qa_attempted": True,
        "transcript_available": qa["transcript_available"],
        "raw_transcript_committed": False,
        "redacted_transcript_summary_created": qa["transcript_available"],
        "audio_available_observed": audio_available,
        "audio_accessed_downloaded": False,
        "recording_enabled_observed": "yes" if audio_available else "unknown",
        "sensitive_data_requested": qa["sensitive_data_requested"],
        "wrong_agent_detected": observation.wrong_agent_detected,
        "wrong_language_detected": observation.wrong_language_detected,
        "qa": qa,
        "classification_result": qa["classification_result"] if blocker is None else "INCONCLUSIVE",
        "blocker": blocker,
        "safety": {
            "credentials_persisted": False,
            "credentials_printed_logged": False,
            "twilio_mutation_executed": False,
            "elevenlabs_mutation_executed": False,
            "webhook_mutation_executed": False,
            "new_calls_attempted": selected_call_count or (1 if conversation_summary and blocker is None else 0),
            "outbound_call_called": False,
            "raw_transcript_committed": False,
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


def run_functional_inbound_call(
    *,
    twilio_account_sid: str,
    twilio_auth_token: str,
    elevenlabs_api_key: str,
    observation: FunctionalObservation,
    twilio_inventory_client: Any,
    twilio_metadata_client: Any,
    elevenlabs_inventory_client: Any,
    elevenlabs_functional_client: ElevenLabsFunctionalClient,
    private_root: Path = PRIVATE_ROOT,
    sanitized_output: Path = SANITIZED_RESULT_PATH,
    wait_seconds: int = MAX_WINDOW_SECONDS,
    window_start_override: datetime | None = None,
    window_end_override: datetime | None = None,
) -> dict[str, Any]:
    private_root = ensure_private_root(private_root)
    private_root.mkdir(parents=True, exist_ok=True)
    pre_state, decision, preflight = run_preflight(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=twilio_inventory_client,
        elevenlabs_client=elevenlabs_inventory_client,
    )
    blocker = first_blocker(preflight, True, True)
    if blocker is None and not decision.selected_agent:
        blocker = "preflight_failed_selected_agent"
    window_start = window_start_override or datetime.now(timezone.utc)
    if window_end_override is None and blocker is None:
        time.sleep(max(0, min(wait_seconds, MAX_WINDOW_SECONDS)))
    window_end = window_end_override or datetime.now(timezone.utc)
    twilio_calls: list[dict[str, Any]] = []
    twilio_calls_all: list[dict[str, Any]] = []
    conversations_raw: Any = {}
    conversation_summary: dict[str, Any] | None = None
    conversation_detail: Any = {}
    transcript: list[dict[str, str]] = []
    if blocker is None:
        calls_raw = fetch_twilio_calls(
            twilio_account_sid=twilio_account_sid,
            twilio_auth_token=twilio_auth_token,
            twilio_client=twilio_metadata_client,
        )
        twilio_calls_all = filter_inbound_calls(
            calls_raw,
            decision.twilio_candidate.phone_number if decision.twilio_candidate else None,
            window_start - timedelta(seconds=30),
            window_end,
        )
        conversations_raw = fetch_conversations(
            client=elevenlabs_functional_client,
            api_key=elevenlabs_api_key,
            agent_id=decision.selected_agent.agent_id,
            window_start=window_start,
            window_end=window_end,
        )
        conversation_summary = choose_conversation(
            conversations_raw,
            decision.selected_agent.agent_id,
            window_start,
            window_end,
        )
        if conversation_summary and isinstance(conversation_summary.get("conversation_id"), str):
            conversation_detail = fetch_conversation_detail(
                client=elevenlabs_functional_client,
                api_key=elevenlabs_api_key,
                conversation_id=conversation_summary["conversation_id"],
            )
            transcript = extract_transcript(conversation_detail)
        twilio_calls = select_functional_twilio_call(twilio_calls_all, conversation_summary)
    redacted_transcript = build_redacted_transcript(transcript)
    qa = build_qa(redacted_transcript, observation)
    result = build_sanitized_result(
        preflight=preflight,
        window_start=window_start,
        window_end=window_end,
        twilio_calls=twilio_calls,
        conversation_summary=sanitize_conversation_summary(conversation_summary),
        conversation_detail=sanitize_conversation_detail(conversation_detail),
        transcript=redacted_transcript,
        qa=qa,
        observation=observation,
        blocker=blocker,
        twilio_lookback_count=len(twilio_calls_all),
    )
    write_json(
        private_root / PRIVATE_PROVIDER_PATH.name,
        {
            "generated_at": utc_now(),
            "pre_state_private": json_safe(pre_state),
            "twilio_calls_private": twilio_calls,
            "elevenlabs_conversations_private": conversations_raw,
            "elevenlabs_conversation_detail_private": conversation_detail,
            "manual_observation": observation.__dict__,
        },
    )
    write_json(
        private_root / PRIVATE_TRANSCRIPT_PATH.name,
        {
            "generated_at": utc_now(),
            "raw_transcript_private": transcript,
            "redacted_transcript_private": redacted_transcript,
            "qa_sanitized": qa,
        },
    )
    write_sanitized(sanitized_output, result)
    return result


def select_functional_twilio_call(calls: list[dict[str, Any]], conversation_summary: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not calls:
        return []
    conversation_started: datetime | None = None
    if conversation_summary and isinstance(conversation_summary.get("start_time_unix_secs"), int | float):
        conversation_started = datetime.fromtimestamp(conversation_summary["start_time_unix_secs"], timezone.utc)
    if conversation_started:
        return [
            min(
                calls,
                key=lambda call: abs(
                    (
                        (parse_twilio_time(call.get("start_time") or call.get("date_created")) or conversation_started)
                        - conversation_started
                    ).total_seconds()
                ),
            )
        ]
    return [
        max(
            calls,
            key=lambda call: parse_twilio_time(call.get("start_time") or call.get("date_created")) or datetime.min.replace(tzinfo=timezone.utc),
        )
    ]


def sanitize_conversation_summary(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if not value:
        return None
    return {
        "status": safe_value(value.get("status")),
        "direction": safe_value(value.get("direction")),
        "call_duration_secs_present": value.get("call_duration_secs") is not None,
        "message_count_present": value.get("message_count") is not None,
        "main_language": safe_value(value.get("main_language")),
    }


def json_safe(value: Any) -> Any:
    if is_dataclass(value):
        return json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(key): json_safe(child) for key, child in value.items()}
    if isinstance(value, list | tuple):
        return [json_safe(child) for child in value]
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def sanitize_conversation_detail(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    metadata = value.get("metadata") if isinstance(value.get("metadata"), dict) else {}
    return {
        "status": safe_value(value.get("status")),
        "has_audio": bool(value.get("has_audio")),
        "has_user_audio": bool(value.get("has_user_audio")),
        "has_response_audio": bool(value.get("has_response_audio")),
        "duration_present": metadata.get("call_duration_secs") is not None,
        "transcript_present": isinstance(value.get("transcript"), list) and bool(value.get("transcript")),
    }


def safe_value(value: Any) -> str:
    if value is None:
        return "none"
    return redact_string(redact_transcript_text(str(value)))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def prompt_yes_no(label: str) -> bool:
    value = input(f"{label} (si/no): ").strip().lower()
    return value in {"y", "yes", "si", "sí", "s"}


def prompt_spanish_choice(label: str, options: dict[str, str], default: str) -> str:
    option_text = " / ".join(options)
    value = input(f"{label} ({option_text}) [{default}]: ").strip().lower()
    return options.get(value, options.get(default, default))


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one R02 functional inbound call with redacted transcript QA.")
    parser.add_argument("--private-root", type=Path, default=PRIVATE_ROOT)
    parser.add_argument("--sanitized-output", type=Path, default=SANITIZED_RESULT_PATH)
    parser.add_argument("--wait-seconds", type=int, default=MAX_WINDOW_SECONDS)
    parser.add_argument(
        "--post-call-lookback-minutes",
        type=int,
        default=0,
        help="Read metadata/transcript for a completed manual call in the recent lookback window without opening a call window.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    try:
        return run_main(args)
    except Exception as exc:  # noqa: BLE001
        write_failure_result(args.private_root, args.sanitized_output, exc)
        print(f"R02_FUNCTIONAL_INBOUND_CALL_FAILED error_class={exc.__class__.__name__}")
        return 1


def write_failure_result(private_root: Path, sanitized_output: Path, exc: Exception) -> None:
    root = ensure_private_root(private_root)
    root.mkdir(parents=True, exist_ok=True)
    result = {
        "generated_at": utc_now(),
        "embedded_call_approval_recognized": EMBEDDED_CALL_APPROVAL,
        "embedded_caller_authorization_recognized": EMBEDDED_CALLER_AUTHORIZATION,
        "embedded_transcript_qa_approval_recognized": EMBEDDED_TRANSCRIPT_QA_APPROVAL,
        "blocker": "runtime_error_before_result",
        "error_class": exc.__class__.__name__,
        "credentials_persisted": False,
        "credentials_printed_logged": False,
        "new_inbound_calls_attempted_count": 0,
        "outbound_call_called": False,
        "transcript_qa_attempted": False,
        "raw_transcript_committed": False,
        "audio_accessed_downloaded": False,
        "classification_result": "INCONCLUSIVE",
        "safety": {
            "credentials_persisted": False,
            "credentials_printed_logged": False,
            "twilio_mutation_executed": False,
            "elevenlabs_mutation_executed": False,
            "webhook_mutation_executed": False,
            "new_calls_attempted": 0,
            "outbound_call_called": False,
            "raw_transcript_committed": False,
            "audio_accessed_downloaded": False,
            "secrets_committed": False,
            "phone_numbers_exposed": False,
            "provider_ids_exposed": False,
            "provider_egress_final_state": False,
            "live_calls_final_state": False,
        },
    }
    assert_no_sanitized_leaks(result)
    write_sanitized(sanitized_output, result)


def run_main(args: argparse.Namespace) -> int:
    twilio_account_sid = getpass.getpass("Ingresa el Account SID de Twilio: ")
    twilio_auth_token = getpass.getpass("Ingresa el Auth Token de Twilio: ")
    elevenlabs_api_key = getpass.getpass("Ingresa la API key de ElevenLabs: ")
    print("Aprobacion embebida reconocida: una llamada inbound funcional controlada.")
    print("Autorizacion embebida del numero llamante reconocida.")
    print("Aprobacion embebida de QA con transcript redactado reconocida.")
    _, _, preflight = run_preflight(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        twilio_client=UrllibTwilioReadOnlyClient(),
        elevenlabs_client=UrllibElevenLabsSyncClient(),
    )
    blocker = first_blocker(preflight, True, True)
    if blocker:
        print(f"NO_GO preflight={blocker}")
        observation = FunctionalObservation(False, False, False, False, False, False, "not_evaluated", "not_reached", False, False, False, False, "preflight_blocked")
        result = run_functional_inbound_call(
            twilio_account_sid=twilio_account_sid,
            twilio_auth_token=twilio_auth_token,
            elevenlabs_api_key=elevenlabs_api_key,
            observation=observation,
            twilio_inventory_client=UrllibTwilioReadOnlyClient(),
            twilio_metadata_client=UrllibTwilioMetadataClient(),
            elevenlabs_inventory_client=UrllibElevenLabsSyncClient(),
            elevenlabs_functional_client=ElevenLabsFunctionalClient(),
            private_root=args.private_root,
            sanitized_output=args.sanitized_output,
            wait_seconds=0,
        )
        print(f"R02_FUNCTIONAL_INBOUND_CALL_COMPLETE classification={result['classification_result']}")
        return 1

    if args.post_call_lookback_minutes > 0:
        window_end = datetime.now(timezone.utc)
        window_start = window_end - timedelta(minutes=min(args.post_call_lookback_minutes, 60))
        print(f"Post-call read-only mode. Lookback minutes: {min(args.post_call_lookback_minutes, 60)}.")
        print("No hagas otra llamada. Reporta la observacion manual de la llamada ya realizada.")
    else:
        print("")
        print("Guion de llamada, una sola vez:")
        print("1. Hola, buenos dias.")
        print("2. Quiero programar una cita.")
        print("3. Es para orientacion inicial.")
        print("4. Tienen disponibilidad manana en la manana?")
        print("5. Si no se puede confirmar, quiero que me expliquen como queda registrada la solicitud.")
        print("6. Y si no puedes ayudarme, quiero hablar con una persona.")
        print("7. Gracias.")
        print("")
        print("Ejecuta una sola llamada ahora. No repitas. Ventana maxima 5 minutos.")
        window_seconds = min(args.wait_seconds, MAX_WINDOW_SECONDS)
        window_start = datetime.now(timezone.utc)
        time.sleep(max(0, window_seconds))
        window_end = datetime.now(timezone.utc)
        print("Ventana cerrada. Reporta observacion manual.")
    observation = FunctionalObservation(
        call_arrived=prompt_yes_no("La llamada llego"),
        agent_answered=prompt_yes_no("El asistente respondio"),
        agent_spoke_spanish=prompt_yes_no("El asistente hablo en espanol"),
        first_message_correct=prompt_yes_no("El primer mensaje fue correcto para CEDCO"),
        followed_script=prompt_yes_no("La llamada siguio el guion funcional"),
        appointment_intent_handled=prompt_yes_no("El asistente manejo la intencion de agendar cita"),
        availability_handling=prompt_spanish_choice(
            "Disponibilidad",
            {
                "no_invento": "not_invented",
                "invento": "invented",
                "no_evaluado": "not_evaluated",
            },
            "no_evaluado",
        ),
        handoff_behavior=prompt_spanish_choice(
            "Comportamiento de transferencia a humano",
            {
                "ofrecio": "offered",
                "intento": "attempted",
                "fallo": "failed",
                "no_llego": "not_reached",
            },
            "no_llego",
        ),
        call_quality_acceptable=prompt_yes_no("La calidad de la llamada fue aceptable"),
        sensitive_data_requested=prompt_yes_no("Pidio datos sensibles"),
        wrong_agent_detected=prompt_yes_no("Detectaste agente incorrecto"),
        wrong_language_detected=prompt_yes_no("Detectaste idioma incorrecto"),
        unexpected_behavior=input("Comportamiento inesperado, o escribe 'ninguno': ").strip(),
    )
    result = run_functional_inbound_call(
        twilio_account_sid=twilio_account_sid,
        twilio_auth_token=twilio_auth_token,
        elevenlabs_api_key=elevenlabs_api_key,
        observation=observation,
        twilio_inventory_client=UrllibTwilioReadOnlyClient(),
        twilio_metadata_client=UrllibTwilioMetadataClient(),
        elevenlabs_inventory_client=UrllibElevenLabsSyncClient(),
        elevenlabs_functional_client=ElevenLabsFunctionalClient(),
        private_root=args.private_root,
        sanitized_output=args.sanitized_output,
        wait_seconds=0,
        window_start_override=window_start,
        window_end_override=window_end,
    )
    print(
        "R02_FUNCTIONAL_INBOUND_CALL_COMPLETE "
        f"inbound_count={result['new_inbound_calls_attempted_count']} "
        f"transcript_available={str(result['transcript_available']).lower()} "
        f"classification={result['classification_result']} "
        "outbound_call=false audio_access=false"
    )
    return 0 if result.get("blocker") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
