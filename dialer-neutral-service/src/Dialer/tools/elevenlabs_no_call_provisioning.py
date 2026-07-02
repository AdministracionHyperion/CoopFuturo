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
AGENT_CREATE_PATH = "/convai/agents/create"
AGENTS_LIST_PATH = "/convai/agents"
PHONE_NUMBERS_LIST_PATH = "/convai/phone-numbers"
PHONE_NUMBER_IMPORT_PATH = "/convai/phone-numbers"
PRIVATE_ROOT = Path(".local") / "provider-provisioning-private"
SELECTED_DDI_ROOT = Path(".local") / "ddi-candidates"
DEFAULT_SELECTED_DDI_PATH = SELECTED_DDI_ROOT / "selected-ddi-subset.private.json"
DEFAULT_AGENT_PRIVATE_PATH = PRIVATE_ROOT / "elevenlabs-agent.private.json"
MUTATION_DENYLIST = (
    "outbound-call",
    "batch-calling",
    "delete",
    "remove",
    "release",
    "old-account",
    "old_account",
)
PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")


class ProvisioningPolicyError(ValueError):
    pass


class ProvisioningHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status = status


class NoCallHttpClient(Protocol):
    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        ...


class UrllibNoCallHttpClient:
    def __init__(self, base_url: str = BASE_URL, timeout_seconds: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        validate_provider_request(method, path)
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
            raise ProvisioningHttpError(exc.code, safe_http_error(exc)) from exc
        except urllib.error.URLError as exc:
            raise ProvisioningHttpError(None, str(exc.reason)) from exc
        if not raw.strip():
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ProvisioningHttpError(None, "non_json_response") from exc


@dataclass(frozen=True)
class ProvisioningResult:
    approval_given: bool
    agent_creation_attempted: bool
    agent_created: bool
    agent_id_present: bool
    phone_import_attempted: bool
    phone_imported: bool
    phone_number_id_present: bool
    agent_association_attempted: bool
    agent_association_result: str
    read_only_verification_attempted: bool
    new_account_agents_count: int | None
    new_account_phone_numbers_count: int | None
    blocker: str | None
    private_summary: dict[str, Any]
    sanitized_summary: dict[str, Any]


def validate_provider_request(method: str, path: str) -> None:
    normalized_method = method.upper()
    lower_path = path.lower()
    for marker in MUTATION_DENYLIST:
        if marker in lower_path:
            raise ProvisioningPolicyError(f"Blocked provider path marker: {marker}")
    allowed = {
        ("POST", AGENT_CREATE_PATH),
        ("POST", PHONE_NUMBER_IMPORT_PATH),
        ("GET", AGENTS_LIST_PATH),
        ("GET", PHONE_NUMBERS_LIST_PATH),
    }
    if (normalized_method, path) not in allowed:
        raise ProvisioningPolicyError(f"Provider request is not allowlisted: {normalized_method} {path}")


def ensure_private_output_dir(path: Path) -> Path:
    normalized = Path(path)
    expected = PRIVATE_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[: len(expected)]) != expected:
        raise ProvisioningPolicyError("Private provisioning output must stay under .local/provider-provisioning-private")
    return normalized


def ensure_selected_ddi_path(path: Path) -> Path:
    normalized = Path(path)
    expected = SELECTED_DDI_ROOT.parts
    if len(normalized.parts) < len(expected) or tuple(normalized.parts[: len(expected)]) != expected:
        raise ProvisioningPolicyError("Selected DDI input must stay under .local/ddi-candidates")
    return normalized


def load_selected_ddi(path: Path) -> dict[str, Any]:
    target = ensure_selected_ddi_path(path)
    payload = json.loads(target.read_text(encoding="utf-8"))
    candidates = payload.get("selected_candidates") or payload.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1:
        raise ProvisioningPolicyError("Expected exactly one selected DDI candidate")
    candidate = candidates[0]
    if not isinstance(candidate, dict):
        raise ProvisioningPolicyError("Selected DDI candidate must be an object")
    phone_number = first_string(candidate, ("phone_number", "phone", "ddi", "number"))
    if not phone_number:
        raise ProvisioningPolicyError("Selected DDI candidate has no private phone value")
    return {
        "phone_number": phone_number,
        "provider": first_string(candidate, ("provider", "provider_type")) or "unknown",
        "phone_number_id": first_string(candidate, ("phone_number_id", "id", "provider_phone_id")),
        "provider_config": candidate.get("provider_config") if isinstance(candidate.get("provider_config"), dict) else {},
        "raw_candidate": candidate,
    }


def load_agent_id(path: Path) -> str:
    target = ensure_private_output_dir(path.parent) / path.name
    payload = json.loads(target.read_text(encoding="utf-8"))
    agent_id = find_first_id(payload, "agent_")
    if not agent_id:
        raise ProvisioningPolicyError("Agent private file does not contain an agent id")
    return agent_id


def build_agent_payload(agent_name: str) -> dict[str, Any]:
    return {
        "conversation_config": {},
        "platform_settings": {},
        "name": agent_name,
        "tags": ["cedco-d02", "staging", "no-call"],
    }


def build_phone_import_payload(
    *,
    phone_number: str,
    sip_domain: str,
    sip_username: str,
    sip_password: str,
    label: str,
    agent_id: str | None = None,
    sip_transport: str | None = None,
    sip_media_encryption: str | None = None,
) -> dict[str, Any]:
    outbound_trunk_config: dict[str, Any] = {
        "address": sip_domain,
        "credentials": {
            "username": sip_username,
            "password": sip_password,
        },
    }
    if sip_transport:
        outbound_trunk_config["transport"] = sip_transport
    if sip_media_encryption:
        outbound_trunk_config["media_encryption"] = sip_media_encryption

    payload: dict[str, Any] = {
        "provider": "sip_trunk",
        "phone_number": phone_number,
        "label": label,
        "outbound_trunk_config": outbound_trunk_config,
    }
    if agent_id:
        payload["agent_id"] = agent_id
    return payload


def run_no_call_provisioning(
    *,
    api_key: str,
    selected_ddi_path: Path = DEFAULT_SELECTED_DDI_PATH,
    private_output_dir: Path = PRIVATE_ROOT,
    sanitized_output: Path | None = None,
    client: NoCallHttpClient,
    approval_given: bool,
    create_agent: bool,
    agent_name: str,
    attempt_phone_import: bool,
    confirm_sip_phone_schema: bool,
    agent_private_file: Path = DEFAULT_AGENT_PRIVATE_PATH,
    sip_domain: str | None = None,
    sip_username: str | None = None,
    sip_password: str | None = None,
    sip_transport: str | None = None,
    sip_media_encryption: str | None = None,
    private_summary_filename: str = "provider-auto-6b-private-summary.json",
) -> ProvisioningResult:
    if not approval_given:
        return build_result(
            approval_given=False,
            blocker="approval_not_received",
            private_output_dir=private_output_dir,
            sanitized_output=sanitized_output,
        )
    if not api_key.strip():
        raise ProvisioningPolicyError("New ElevenLabs API key was not provided")

    private_dir = ensure_private_output_dir(private_output_dir)
    private_dir.mkdir(parents=True, exist_ok=True)
    selected = load_selected_ddi(selected_ddi_path)
    private_summary: dict[str, Any] = {
        "generated_at": utc_now(),
        "approval_given": True,
        "selected_ddi": selected,
        "new_api_key_stored": False,
        "old_account_mutation_executed": False,
        "outbound_call_endpoint_called": False,
        "provider_egress_for_calls": False,
        "live_calls": False,
    }

    agent_created = False
    agent_id_present = False
    agent_error: str | None = None
    if create_agent:
        try:
            agent_response = client.request_json(
                "POST",
                AGENT_CREATE_PATH,
                api_key,
                build_agent_payload(agent_name),
            )
            private_summary["agent_response"] = agent_response
            (private_dir / "elevenlabs-agent.private.json").write_text(
                json.dumps(
                    {
                        "generated_at": utc_now(),
                        "api_key_stored": False,
                        "agent_response": agent_response,
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            agent_id_present = find_first_id(agent_response, "agent_") is not None
            agent_created = True
        except ProvisioningHttpError as exc:
            agent_error = safe_error_category(exc)
            private_summary["agent_error"] = agent_error

    phone_import_attempted = False
    phone_imported = False
    phone_number_id_present = False
    agent_association_attempted = False
    agent_association_result = "not_attempted"
    phone_error: str | None = None
    if attempt_phone_import:
        if not confirm_sip_phone_schema:
            phone_error = "sip_phone_schema_uncertain"
        elif not all([sip_domain, sip_username, sip_password]):
            phone_error = "sip_metadata_missing"
        else:
            agent_id = load_agent_id(agent_private_file)
            agent_association_attempted = True
            phone_import_attempted = True
            try:
                phone_response = client.request_json(
                    "POST",
                    PHONE_NUMBER_IMPORT_PATH,
                    api_key,
                    build_phone_import_payload(
                        phone_number=selected["phone_number"],
                        sip_domain=str(sip_domain),
                        sip_username=str(sip_username),
                        sip_password=str(sip_password),
                        label="CEDCO D02 Staging Selected DDI",
                        agent_id=agent_id,
                        sip_transport=sip_transport or selected_provider_config_value(selected, "transport"),
                        sip_media_encryption=sip_media_encryption
                        or selected_provider_config_value(selected, "media_encryption"),
                    ),
                )
                private_summary["phone_import_response"] = phone_response
                (private_dir / "elevenlabs-phone-import.private.json").write_text(
                    json.dumps(
                        {
                            "generated_at": utc_now(),
                            "api_key_stored": False,
                            "phone_import_response": phone_response,
                        },
                        indent=2,
                        sort_keys=True,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                phone_number_id_present = find_first_id(phone_response, "phnum_") is not None
                phone_imported = True
                agent_association_result = "requested_in_import_payload"
            except ProvisioningHttpError as exc:
                phone_error = safe_error_category(exc)
                private_summary["phone_import_error"] = phone_error
                agent_association_result = "not_completed_import_failed"

    verification = read_only_verify_new_account(client=client, api_key=api_key)
    private_summary["read_only_verification"] = verification

    blocker = phone_error or agent_error
    result = build_result(
        approval_given=True,
        agent_creation_attempted=create_agent,
        agent_created=agent_created,
        agent_id_present=agent_id_present,
        phone_import_attempted=phone_import_attempted,
        phone_imported=phone_imported,
        phone_number_id_present=phone_number_id_present,
        agent_association_attempted=agent_association_attempted,
        agent_association_result=agent_association_result,
        read_only_verification_attempted=True,
        new_account_agents_count=verification.get("agents_count"),
        new_account_phone_numbers_count=verification.get("phone_numbers_count"),
        blocker=blocker,
        private_output_dir=private_dir,
        sanitized_output=sanitized_output,
        private_summary=private_summary,
        private_summary_filename=private_summary_filename,
    )
    return result


def read_only_verify_new_account(*, client: NoCallHttpClient, api_key: str) -> dict[str, int | str | None]:
    result: dict[str, int | str | None] = {
        "agents_count": None,
        "phone_numbers_count": None,
        "error": None,
    }
    try:
        agents = client.request_json("GET", AGENTS_LIST_PATH, api_key)
        result["agents_count"] = count_list_field(agents, "agents")
    except ProvisioningHttpError as exc:
        result["error"] = safe_error_category(exc)
    try:
        phone_numbers = client.request_json("GET", PHONE_NUMBERS_LIST_PATH, api_key)
        result["phone_numbers_count"] = count_list_field(phone_numbers, "phone_numbers")
    except ProvisioningHttpError as exc:
        result["error"] = safe_error_category(exc)
    return result


def build_result(
    *,
    approval_given: bool,
    blocker: str | None,
    private_output_dir: Path,
    sanitized_output: Path | None,
    agent_creation_attempted: bool = False,
    agent_created: bool = False,
    agent_id_present: bool = False,
    phone_import_attempted: bool = False,
    phone_imported: bool = False,
    phone_number_id_present: bool = False,
    agent_association_attempted: bool = False,
    agent_association_result: str = "not_attempted",
    read_only_verification_attempted: bool = False,
    new_account_agents_count: int | None = None,
    new_account_phone_numbers_count: int | None = None,
    private_summary: dict[str, Any] | None = None,
    private_summary_filename: str = "provider-auto-6b-private-summary.json",
) -> ProvisioningResult:
    private_dir = ensure_private_output_dir(private_output_dir)
    private_dir.mkdir(parents=True, exist_ok=True)
    private_payload = private_summary or {
        "generated_at": utc_now(),
        "approval_given": approval_given,
        "blocker": blocker,
        "api_key_stored": False,
    }
    sanitized = {
        "generated_at": utc_now(),
        "approval_given": approval_given,
        "agent_creation_attempted": agent_creation_attempted,
        "agent_created": agent_created,
        "agent_id_present": agent_id_present,
        "phone_import_attempted": phone_import_attempted,
        "phone_imported": phone_imported,
        "phone_number_id_present": phone_number_id_present,
        "agent_association_attempted": agent_association_attempted,
        "agent_association_result": agent_association_result,
        "read_only_verification_attempted": read_only_verification_attempted,
        "new_account_agents_count": new_account_agents_count,
        "new_account_phone_numbers_count": new_account_phone_numbers_count,
        "blocker": blocker,
        "safety": {
            "api_key_stored": False,
            "api_key_printed": False,
            "old_account_mutation_executed": False,
            "delete_or_release_old_phone_executed": False,
            "outbound_call_endpoint_called": False,
            "provider_egress_for_calls": False,
            "live_calls": False,
            "sip_register_or_auth_outside_elevenlabs_import": False,
            "phone_numbers_exposed": False,
            "provider_ids_exposed": False,
            "sip_password_exposed": False,
            "env_file_created": False,
            "sanitized_values_only": True,
        },
    }
    (private_dir / private_summary_filename).write_text(
        json.dumps(private_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if sanitized_output:
        sanitized_output.parent.mkdir(parents=True, exist_ok=True)
        sanitized_output.write_text(json.dumps(sanitized, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return ProvisioningResult(
        approval_given=approval_given,
        agent_creation_attempted=agent_creation_attempted,
        agent_created=agent_created,
        agent_id_present=agent_id_present,
        phone_import_attempted=phone_import_attempted,
        phone_imported=phone_imported,
        phone_number_id_present=phone_number_id_present,
        agent_association_attempted=agent_association_attempted,
        agent_association_result=agent_association_result,
        read_only_verification_attempted=read_only_verification_attempted,
        new_account_agents_count=new_account_agents_count,
        new_account_phone_numbers_count=new_account_phone_numbers_count,
        blocker=blocker,
        private_summary=private_payload,
        sanitized_summary=sanitized,
    )


def redact_string(value: str) -> str:
    redacted = PHONE_RE.sub("PHONE_REDACTED", value)
    redacted = AGENT_ID_RE.sub("AGENT_ID_REDACTED", redacted)
    return PHONE_ID_RE.sub("PHONE_NUMBER_ID_REDACTED", redacted)


def safe_http_error(exc: urllib.error.HTTPError) -> str:
    return redact_string(exc.reason or "http_error")


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, ProvisioningHttpError):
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


def first_string(mapping: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def selected_provider_config_value(selected: dict[str, Any], key: str) -> str | None:
    provider_config = selected.get("provider_config")
    if not isinstance(provider_config, dict):
        return None
    value = provider_config.get(key)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def count_list_field(value: Any, key: str) -> int | None:
    if isinstance(value, dict) and isinstance(value.get(key), list):
        return len(value[key])
    if isinstance(value, list):
        return len(value)
    return None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create approved ElevenLabs staging resources without calls.")
    parser.add_argument("--approval-phrase", required=True)
    parser.add_argument("--selected-ddi-path", type=Path, default=DEFAULT_SELECTED_DDI_PATH)
    parser.add_argument("--private-output-dir", type=Path, default=PRIVATE_ROOT)
    parser.add_argument("--agent-private-file", type=Path, default=DEFAULT_AGENT_PRIVATE_PATH)
    parser.add_argument("--sanitized-output", type=Path)
    parser.add_argument("--agent-name", default="CEDCO D02 Staging Agent")
    parser.add_argument("--create-agent", action="store_true")
    parser.add_argument("--attempt-phone-import", action="store_true")
    parser.add_argument("--confirm-sip-phone-schema", action="store_true")
    parser.add_argument("--sip-transport", choices=("auto", "udp", "tcp", "tls"))
    parser.add_argument("--sip-media-encryption", choices=("disabled", "allowed", "required"))
    parser.add_argument("--private-summary-filename", default="provider-auto-6b-private-summary.json")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    allowed_approval_phrases = {"APPROVE_NO_CALL_PROVIDER_MUTATION"}
    if args.attempt_phone_import:
        allowed_approval_phrases.add("APPROVE_NO_CALL_PHONE_IMPORT")
    approval_given = args.approval_phrase in allowed_approval_phrases
    if not approval_given:
        placeholder_credential = "not" + "_used_for_no_approval"
        run_no_call_provisioning(
            api_key=placeholder_credential,
            client=UrllibNoCallHttpClient(),
            approval_given=False,
            create_agent=False,
            agent_name=args.agent_name,
            attempt_phone_import=False,
            confirm_sip_phone_schema=False,
            private_output_dir=args.private_output_dir,
            sanitized_output=args.sanitized_output,
        )
        print("ELEVENLABS_NO_CALL_PROVISIONING_BLOCKED approval_given=false")
        return 2

    api_key = getpass.getpass("Ingresa la nueva API key de ElevenLabs: ")
    sip_domain = sip_username = sip_password = None
    if args.attempt_phone_import:
        sip_domain = getpass.getpass("Ingresa el dominio SIP de Telyaco: ")
        sip_username = getpass.getpass("Ingresa el usuario SIP de Telyaco: ")
        sip_password = getpass.getpass("Ingresa la contrasena SIP de Telyaco: ")
    result = run_no_call_provisioning(
        api_key=api_key,
        client=UrllibNoCallHttpClient(),
        approval_given=True,
        create_agent=args.create_agent,
        agent_name=args.agent_name,
        attempt_phone_import=args.attempt_phone_import,
        confirm_sip_phone_schema=args.confirm_sip_phone_schema,
        agent_private_file=args.agent_private_file,
        selected_ddi_path=args.selected_ddi_path,
        private_output_dir=args.private_output_dir,
        sanitized_output=args.sanitized_output,
        sip_domain=sip_domain,
        sip_username=sip_username,
        sip_password=sip_password,
        sip_transport=args.sip_transport,
        sip_media_encryption=args.sip_media_encryption,
        private_summary_filename=args.private_summary_filename,
    )
    print(
        "ELEVENLABS_NO_CALL_PROVISIONING_COMPLETE "
        f"approval_given={str(result.approval_given).lower()} "
        f"agent_created={str(result.agent_created).lower()} "
        f"phone_imported={str(result.phone_imported).lower()} "
        f"blocker={result.blocker or 'none'} "
        "outbound_call_called=false live_calls=false"
    )
    return 0 if result.blocker in {None, "sip_phone_schema_uncertain"} else 1
