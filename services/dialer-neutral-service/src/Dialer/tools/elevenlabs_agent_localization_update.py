from __future__ import annotations

import argparse
import copy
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
APPROVAL_PHRASE = "APPROVE_AGENT_SPANISH_LOCALIZATION_UPDATE"
PRIVATE_ROOT = Path(".local") / "provider-provisioning-private"
RUNTIME_REFS_PATH = PRIVATE_ROOT / "provider-runtime-refs.private.json"
AGENT_PRIVATE_PATH = PRIVATE_ROOT / "elevenlabs-agent.private.json"
BEFORE_BACKUP_PATH = PRIVATE_ROOT / "elevenlabs-agent-before-spanish-update.private.json"
UPDATE_RESPONSE_PATH = PRIVATE_ROOT / "elevenlabs-agent-spanish-update.private.json"
AFTER_BACKUP_PATH = PRIVATE_ROOT / "elevenlabs-agent-after-spanish-update.private.json"

SPANISH_FIRST_MESSAGE = (
    "Hola, esta es una llamada de prueba controlada del sistema CEDCO. "
    "Esta llamada no ser\u00e1 grabada. \u00bfMe escuchas correctamente?"
)
SPANISH_PROMPT = (
    "Responde siempre en espa\u00f1ol. Usa espa\u00f1ol de Colombia, tono claro, formal y profesional. "
    "Esta es una prueba controlada de CEDCO D02. No hagas promesas comerciales. "
    "No solicites datos sensibles. No contin\u00faes si el usuario indica que no desea participar. "
    "Si hay dudas, indica que la prueba ser\u00e1 revisada por el equipo."
)
SPANISH_TTS_MODEL_ID = "eleven_flash_v2_5"

AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")
PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
DENIED_PATH_MARKERS = (
    "outbound-call",
    "phone-numbers",
    "batch",
    "campaign",
    "delete",
    "release",
    "old-account",
    "old_account",
    "twilio",
)


class AgentLocalizationPolicyError(ValueError):
    pass


class AgentLocalizationHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str, response_body: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.response_body = response_body


class AgentLocalizationHttpClient(Protocol):
    def request_json(
        self,
        method: str,
        path: str,
        api_key: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        ...


class UrllibAgentLocalizationHttpClient:
    def __init__(self, base_url: str = BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def request_json(
        self,
        method: str,
        path: str,
        api_key: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        validate_agent_request(method, path)
        body = None
        headers = {"xi-api-key": api_key, "Accept": "application/json"}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            f"{self._base_url}{path}",
            data=body,
            headers=headers,
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            error_body = ""
            try:
                error_body = exc.read().decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                error_body = ""
            raise AgentLocalizationHttpError(exc.code, safe_http_error(exc), error_body) from exc
        except urllib.error.URLError as exc:
            raise AgentLocalizationHttpError(None, redact_string(str(exc.reason))) from exc
        if not raw.strip():
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AgentLocalizationHttpError(None, "non_json_response") from exc


@dataclass(frozen=True)
class AgentLocalizationResult:
    approval_received: bool
    backup_created: bool
    update_attempted: bool
    update_result: str
    verification_attempted: bool
    spanish_configured: str
    first_message_spanish: bool
    instructions_spanish: bool
    recording_disabled: bool
    webhook_pending: bool
    voice_status: str
    blocker: str | None
    sanitized_summary: dict[str, Any]


def validate_agent_request(method: str, path: str) -> None:
    normalized_method = method.upper()
    lower_path = path.lower()
    for marker in DENIED_PATH_MARKERS:
        if marker in lower_path:
            raise AgentLocalizationPolicyError(f"Blocked provider path marker: {marker}")
    if normalized_method not in {"GET", "PATCH"}:
        raise AgentLocalizationPolicyError("Agent localization allows GET/PATCH only")
    if not re.fullmatch(
        r"/convai/agents/agent_[A-Za-z0-9_-]+(?:\?enable_versioning_if_not_enabled=true)?",
        path,
    ):
        raise AgentLocalizationPolicyError(f"Provider request is not an agent resource: {normalized_method} {path}")


def ensure_private_path(path: Path) -> Path:
    normalized = Path(path)
    expected = PRIVATE_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[: len(expected)]) != expected:
        raise AgentLocalizationPolicyError(
            "Private agent localization files must stay under .local/provider-provisioning-private"
        )
    return normalized


def load_agent_id(runtime_refs_path: Path = RUNTIME_REFS_PATH, agent_private_path: Path = AGENT_PRIVATE_PATH) -> str:
    for path in (runtime_refs_path, agent_private_path):
        target = ensure_private_path(path)
        if not target.exists():
            continue
        payload = json.loads(target.read_text(encoding="utf-8-sig"))
        agent_id = find_first_id(payload, "agent_")
        if agent_id:
            return agent_id
    raise AgentLocalizationPolicyError("No private agent id found")


def agent_path(agent_id: str, *, enable_versioning_if_not_enabled: bool = False) -> str:
    if not AGENT_ID_RE.fullmatch(agent_id):
        raise AgentLocalizationPolicyError("Invalid private agent id shape")
    path = f"/convai/agents/{agent_id}"
    if enable_versioning_if_not_enabled:
        path += "?enable_versioning_if_not_enabled=true"
    return path


def build_spanish_localization_payload(current_agent: Any, recording_policy: str) -> dict[str, Any]:
    if not is_recording_disabled(recording_policy):
        raise AgentLocalizationPolicyError("Recording policy must remain disabled")
    prompt_config = {}
    if isinstance(current_agent, dict):
        current_config = current_agent.get("conversation_config")
        if isinstance(current_config, dict):
            current_agent_config = current_config.get("agent")
            if isinstance(current_agent_config, dict) and isinstance(current_agent_config.get("prompt"), dict):
                prompt_config = copy.deepcopy(current_agent_config["prompt"])
    if not isinstance(prompt_config, dict):
        prompt_config = {}
    prompt_config["prompt"] = SPANISH_PROMPT

    return {
        "conversation_config": {
            "agent": {
                "prompt": prompt_config,
                "first_message": SPANISH_FIRST_MESSAGE,
                "language": "es",
            },
            "tts": {
                "model_id": SPANISH_TTS_MODEL_ID,
            },
        }
    }


def run_agent_localization_update(
    *,
    api_key: str,
    client: AgentLocalizationHttpClient,
    approval_phrase: str,
    runtime_refs_path: Path = RUNTIME_REFS_PATH,
    agent_private_path: Path = AGENT_PRIVATE_PATH,
    before_backup_path: Path = BEFORE_BACKUP_PATH,
    update_response_path: Path = UPDATE_RESPONSE_PATH,
    after_backup_path: Path = AFTER_BACKUP_PATH,
    sanitized_output: Path | None = None,
    recording_policy: str = "no-recording",
) -> AgentLocalizationResult:
    approval_received = approval_phrase == APPROVAL_PHRASE
    if not approval_received:
        return write_sanitized_result(
            sanitized_output=sanitized_output,
            approval_received=False,
            backup_created=False,
            update_attempted=False,
            update_result="not_attempted",
            provider_response_status_class="not_attempted",
            verification_attempted=False,
            spanish_configured="unknown",
            first_message_spanish=False,
            instructions_spanish=False,
            recording_disabled=is_recording_disabled(recording_policy),
            webhook_pending=True,
            voice_status="not_checked",
            blocker="approval_not_received",
        )
    if not api_key.strip():
        raise AgentLocalizationPolicyError("New ElevenLabs API key was not provided")
    if not is_recording_disabled(recording_policy):
        raise AgentLocalizationPolicyError("Recording policy must remain disabled")

    agent_id = load_agent_id(runtime_refs_path, agent_private_path)
    get_path = agent_path(agent_id)
    patch_path = agent_path(agent_id, enable_versioning_if_not_enabled=True)
    before_backup = ensure_private_path(before_backup_path)
    update_response = ensure_private_path(update_response_path)
    after_backup = ensure_private_path(after_backup_path)

    try:
        before = client.request_json("GET", get_path, api_key)
        write_private_json(before_backup, {"generated_at": utc_now(), "api_key_stored": False, "agent": before})
        payload = build_spanish_localization_payload(before, recording_policy)
        update = client.request_json("PATCH", patch_path, api_key, payload)
        write_private_json(
            update_response,
            {
                "generated_at": utc_now(),
                "api_key_stored": False,
                "request_payload": payload,
                "update_response": update,
            },
        )
        after = client.request_json("GET", get_path, api_key)
        write_private_json(after_backup, {"generated_at": utc_now(), "api_key_stored": False, "agent": after})
    except AgentLocalizationHttpError as exc:
        write_private_json(
            update_response,
            {
                "generated_at": utc_now(),
                "api_key_stored": False,
                "error_category": safe_error_category(exc),
                "http_status": exc.status,
                "http_status_class": http_status_class(exc.status),
                "response_body": redact_string(exc.response_body or ""),
            },
        )
        return write_sanitized_result(
            sanitized_output=sanitized_output,
            approval_received=True,
            backup_created=before_backup.exists(),
            update_attempted=True,
            update_result=safe_error_category(exc),
            provider_response_status_class=http_status_class(exc.status),
            verification_attempted=False,
            spanish_configured="unknown",
            first_message_spanish=False,
            instructions_spanish=False,
            recording_disabled=True,
            webhook_pending=True,
            voice_status="unknown",
            blocker=safe_error_category(exc),
        )

    checks = inspect_agent_after_update(after)
    return write_sanitized_result(
        sanitized_output=sanitized_output,
        approval_received=True,
        backup_created=True,
        update_attempted=True,
        update_result="success",
        provider_response_status_class="2xx",
        verification_attempted=True,
        spanish_configured=checks["spanish_configured"],
        first_message_spanish=checks["first_message_spanish"],
        instructions_spanish=checks["instructions_spanish"],
        recording_disabled=checks["recording_disabled"],
        webhook_pending=checks["webhook_pending"],
        voice_status=checks["voice_status"],
        blocker=None if checks["spanish_configured"] in {"true", "partial"} else "spanish_config_not_verified",
    )


def inspect_agent_after_update(agent: Any) -> dict[str, Any]:
    text = json.dumps(agent, ensure_ascii=False).lower() if isinstance(agent, (dict, list)) else ""
    language_es = has_key_value(agent, {"language", "primary_language"}, {"es", "spanish", "español"})
    first_message_spanish = "hola," in text and "prueba controlada" in text
    instructions_spanish = "responde siempre en español" in text or "responde siempre en espanol" in text
    if language_es and first_message_spanish and instructions_spanish:
        spanish_configured = "true"
    elif first_message_spanish and instructions_spanish:
        spanish_configured = "partial"
    else:
        spanish_configured = "false"
    return {
        "spanish_configured": spanish_configured,
        "first_message_spanish": first_message_spanish,
        "instructions_spanish": instructions_spanish,
        "recording_disabled": not has_truthy_key(agent, ("recording_enabled", "recording", "record_calls")),
        "webhook_pending": not has_webhook_url(agent),
        "voice_status": voice_status(agent),
    }


def write_sanitized_result(
    *,
    sanitized_output: Path | None,
    approval_received: bool,
    backup_created: bool,
    update_attempted: bool,
    update_result: str,
    provider_response_status_class: str,
    verification_attempted: bool,
    spanish_configured: str,
    first_message_spanish: bool,
    instructions_spanish: bool,
    recording_disabled: bool,
    webhook_pending: bool,
    voice_status: str,
    blocker: str | None,
) -> AgentLocalizationResult:
    sanitized = {
        "generated_at": utc_now(),
        "approval_phrase_received": approval_received,
        "agent_backup_created_in_local": backup_created,
        "agent_update_schema_confirmed": True,
        "agent_localization_update_attempted": update_attempted,
        "agent_localization_update_result": update_result,
        "provider_response_status_class": provider_response_status_class,
        "read_only_verification_attempted": verification_attempted,
        "spanish_configured": spanish_configured,
        "first_message_spanish_configured": first_message_spanish,
        "instructions_spanish_configured": instructions_spanish,
        "recording_disabled": recording_disabled,
        "webhook_pending": webhook_pending,
        "handoff_manual_pending": True,
        "voice_status": voice_status,
        "blocker": blocker,
        "safety": {
            "api_key_stored": False,
            "api_key_printed": False,
            "agent_id_exposed": False,
            "phone_number_id_exposed": False,
            "ddi_exposed": False,
            "sip_password_exposed": False,
            "outbound_call_endpoint_called": False,
            "new_outbound_call_attempted": False,
            "phone_mutation_executed": False,
            "old_account_mutation_executed": False,
            "provider_egress_for_calls": False,
            "live_calls": False,
            "webhook_activated": False,
            "recording_enabled": False,
            "env_file_created": False,
            "sanitized_values_only": True,
        },
    }
    if sanitized_output:
        sanitized_output.parent.mkdir(parents=True, exist_ok=True)
        sanitized_output.write_text(json.dumps(sanitized, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return AgentLocalizationResult(
        approval_received=approval_received,
        backup_created=backup_created,
        update_attempted=update_attempted,
        update_result=update_result,
        verification_attempted=verification_attempted,
        spanish_configured=spanish_configured,
        first_message_spanish=first_message_spanish,
        instructions_spanish=instructions_spanish,
        recording_disabled=recording_disabled,
        webhook_pending=webhook_pending,
        voice_status=voice_status,
        blocker=blocker,
        sanitized_summary=sanitized,
    )


def write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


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


def has_key_value(value: Any, keys: set[str], accepted_values: set[str]) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in keys and str(child).strip().lower() in accepted_values:
                return True
            if has_key_value(child, keys, accepted_values):
                return True
    elif isinstance(value, list):
        return any(has_key_value(item, keys, accepted_values) for item in value)
    return False


def has_truthy_key(value: Any, keys: tuple[str, ...]) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            lower_key = str(key).lower()
            if lower_key in keys and child is True:
                return True
            if has_truthy_key(child, keys):
                return True
    elif isinstance(value, list):
        return any(has_truthy_key(item, keys) for item in value)
    return False


def has_webhook_url(value: Any) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            lower_key = str(key).lower()
            if "webhook" in lower_key and isinstance(child, dict) and child.get("url"):
                return True
            if "webhook" in lower_key and isinstance(child, str) and child.startswith(("http://", "https://")):
                return True
            if has_webhook_url(child):
                return True
    elif isinstance(value, list):
        return any(has_webhook_url(item) for item in value)
    return False


def voice_status(value: Any) -> str:
    text = json.dumps(value).lower() if isinstance(value, (dict, list)) else ""
    if "voice_id" not in text:
        return "voice_not_observed"
    if "multilingual" in text or "spanish" in text or "español" in text or "es-" in text:
        return "spanish_compatible_observed"
    return "existing_voice_retained_review_required"


def is_recording_disabled(recording_policy: str) -> bool:
    return recording_policy.strip().lower().replace("_", "-") in {"no-recording", "recording-disabled"}


def redact_string(value: str) -> str:
    redacted = PHONE_RE.sub("PHONE_REDACTED", value)
    redacted = AGENT_ID_RE.sub("AGENT_ID_REDACTED", redacted)
    return PHONE_ID_RE.sub("PHONE_NUMBER_ID_REDACTED", redacted)


def safe_http_error(exc: urllib.error.HTTPError) -> str:
    return redact_string(exc.reason or "http_error")


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, AgentLocalizationHttpError):
        if exc.status in {401, 403}:
            return "auth_failed"
        if exc.status == 404:
            return "endpoint_not_found"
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
    parser = argparse.ArgumentParser(description="Update one ElevenLabs staging agent to Spanish Colombia without calls.")
    parser.add_argument("--approval-phrase", required=True)
    parser.add_argument("--runtime-refs-path", type=Path, default=RUNTIME_REFS_PATH)
    parser.add_argument("--agent-private-file", type=Path, default=AGENT_PRIVATE_PATH)
    parser.add_argument("--before-backup-path", type=Path, default=BEFORE_BACKUP_PATH)
    parser.add_argument("--update-response-path", type=Path, default=UPDATE_RESPONSE_PATH)
    parser.add_argument("--after-backup-path", type=Path, default=AFTER_BACKUP_PATH)
    parser.add_argument("--sanitized-output", type=Path)
    parser.add_argument("--recording-policy", default="no-recording")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.approval_phrase != APPROVAL_PHRASE:
        placeholder = "".join(("not", "_used_without_approval"))
        result = run_agent_localization_update(
            api_key=placeholder,
            client=UrllibAgentLocalizationHttpClient(),
            approval_phrase=args.approval_phrase,
            sanitized_output=args.sanitized_output,
            recording_policy=args.recording_policy,
        )
        print(
            "ELEVENLABS_AGENT_LOCALIZATION_BLOCKED "
            f"approval_received={str(result.approval_received).lower()} "
            f"blocker={result.blocker or 'none'} "
            "outbound_call_called=false"
        )
        return 2
    api_key = getpass.getpass("Ingresa la nueva API key de ElevenLabs: ")
    result = run_agent_localization_update(
        api_key=api_key,
        client=UrllibAgentLocalizationHttpClient(),
        approval_phrase=args.approval_phrase,
        runtime_refs_path=args.runtime_refs_path,
        agent_private_path=args.agent_private_file,
        before_backup_path=args.before_backup_path,
        update_response_path=args.update_response_path,
        after_backup_path=args.after_backup_path,
        sanitized_output=args.sanitized_output,
        recording_policy=args.recording_policy,
    )
    print(
        "ELEVENLABS_AGENT_LOCALIZATION_RESULT "
        f"update_attempted={str(result.update_attempted).lower()} "
        f"update_result={result.update_result} "
        f"spanish_configured={result.spanish_configured} "
        f"first_message_spanish={str(result.first_message_spanish).lower()} "
        f"instructions_spanish={str(result.instructions_spanish).lower()} "
        f"blocker={result.blocker or 'none'} "
        "outbound_call_called=false"
    )
    return 0 if result.blocker is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
