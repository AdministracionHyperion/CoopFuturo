from __future__ import annotations

import argparse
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


BASE_URL = "https://api.elevenlabs.io/v1"
PRIVATE_ROOT = Path(".local") / "provider-inventory-private"
CANDIDATE_ROOT = Path(".local") / "ddi-candidates"
READONLY_ENDPOINTS = (
    ("user", "/user"),
    ("subscription", "/user/subscription"),
    ("workspace", "/workspace"),
    ("agents", "/convai/agents"),
    ("phone_numbers", "/convai/phone-numbers"),
    ("sip_trunk_metadata", "/convai/sip-trunk"),
)
MUTATION_MARKERS = (
    "outbound-call",
    "batch-calling/submit",
    "batch-calling submit",
    "phone-numbers/post",
    "agents/post",
    "delete",
    "update",
    "create",
)
SECRET_KEY_RE = re.compile(r"(api[_-]?key|authorization|token|secret|password|credential)", re.I)
PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")
SIP_KEY_RE = re.compile(r"(sip|trunk|caller|phone|number|host|domain|address|username)", re.I)


class InventoryPolicyError(ValueError):
    pass


class InventoryHttpError(RuntimeError):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status = status


class ReadonlyHttpClient(Protocol):
    def get_json(self, path: str, api_key: str) -> Any:
        ...


class UrllibReadonlyHttpClient:
    def __init__(self, base_url: str = BASE_URL, timeout_seconds: int = 20) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, api_key: str) -> Any:
        validate_readonly_request("GET", path)
        url = f"{self._base_url}{path}"
        request = urllib.request.Request(
            url,
            headers={"xi-api-key": api_key, "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise InventoryHttpError(exc.code, exc.reason) from exc
        except urllib.error.URLError as exc:
            raise InventoryHttpError(None, str(exc.reason)) from exc
        if not raw.strip():
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InventoryHttpError(None, "non_json_response") from exc


@dataclass(frozen=True)
class EndpointResult:
    name: str
    path: str
    status: str
    http_status: int | None
    item_count: int
    keys_observed: tuple[str, ...]
    error_category: str | None = None
    private_response: Any | None = None


def validate_readonly_request(method: str, path: str) -> None:
    if method.upper() != "GET":
        raise InventoryPolicyError("ElevenLabs inventory allows GET only")
    lower_path = path.lower()
    for marker in MUTATION_MARKERS:
        if marker in lower_path:
            raise InventoryPolicyError(f"Blocked provider mutation path: {marker}")


def ensure_private_output_path(path: Path) -> Path:
    normalized = Path(path)
    parts = normalized.parts
    expected = PRIVATE_ROOT.parts
    if len(parts) < len(expected) or tuple(parts[: len(expected)]) != expected:
        raise InventoryPolicyError("Private inventory output must stay under .local/provider-inventory-private")
    return normalized


def ensure_candidate_output_path(path: Path) -> Path:
    normalized = Path(path)
    parts = normalized.parts
    expected = CANDIDATE_ROOT.parts
    if len(parts) < len(expected) or tuple(parts[: len(expected)]) != expected:
        raise InventoryPolicyError("Private DDI candidate output must stay under .local/ddi-candidates")
    return normalized


def default_private_output_path(account_label: str) -> Path:
    return PRIVATE_ROOT / f"{account_label}-inventory.private.json"


def default_candidate_output_path(account_label: str) -> Path:
    return CANDIDATE_ROOT / f"{account_label}-phone-candidates.private.json"


def run_inventory(
    *,
    account_label: str,
    api_key: str,
    client: ReadonlyHttpClient,
    write_private_local: bool = False,
    sanitized_output: Path | None = None,
    private_output: Path | None = None,
    extract_phone_candidates: bool = False,
    private_candidates_output: Path | None = None,
    sanitized_candidates_output: Path | None = None,
) -> dict[str, Any]:
    if account_label not in {"old", "new"}:
        raise InventoryPolicyError("account label must be old or new")
    if not api_key.strip():
        raise InventoryPolicyError("API key was not provided")

    endpoint_results = [
        collect_endpoint(name=name, path=path, api_key=api_key, client=client)
        for name, path in READONLY_ENDPOINTS
    ]
    sanitized = build_sanitized_inventory(account_label, endpoint_results)

    if sanitized_output:
        write_json(sanitized_output, sanitized)

    if write_private_local:
        target = ensure_private_output_path(private_output or default_private_output_path(account_label))
        private_payload = build_private_inventory(account_label, endpoint_results)
        write_json(target, private_payload)

    if extract_phone_candidates:
        candidates = extract_phone_candidates_from_results(account_label, endpoint_results)
        if private_candidates_output:
            target = ensure_candidate_output_path(private_candidates_output)
        else:
            target = default_candidate_output_path(account_label)
        write_json(target, build_private_candidate_inventory(account_label, candidates))
        if sanitized_candidates_output:
            write_json(
                sanitized_candidates_output,
                build_sanitized_candidate_summary(account_label, candidates),
            )

    return sanitized


def collect_endpoint(
    *,
    name: str,
    path: str,
    api_key: str,
    client: ReadonlyHttpClient,
) -> EndpointResult:
    validate_readonly_request("GET", path)
    try:
        response = client.get_json(path, api_key)
    except InventoryHttpError as exc:
        return EndpointResult(
            name=name,
            path=path,
            status="unavailable",
            http_status=exc.status,
            item_count=0,
            keys_observed=(),
            error_category=safe_error_category(exc),
        )
    except Exception as exc:  # noqa: BLE001
        return EndpointResult(
            name=name,
            path=path,
            status="failed",
            http_status=None,
            item_count=0,
            keys_observed=(),
            error_category=safe_error_category(exc),
        )

    return EndpointResult(
        name=name,
        path=path,
        status="ok",
        http_status=200,
        item_count=count_inventory_items(name, response),
        keys_observed=observed_keys(response),
        private_response=response,
    )


def build_sanitized_inventory(account_label: str, results: list[EndpointResult]) -> dict[str, Any]:
    totals = {result.name: result.item_count for result in results if result.status == "ok"}
    endpoints = [
        {
            "name": result.name,
            "path": result.path,
            "method": "GET",
            "status": result.status,
            "http_status": result.http_status,
            "item_count": result.item_count,
            "keys_observed": list(result.keys_observed),
            "error_category": result.error_category,
        }
        for result in results
    ]
    return {
        "account_label": account_label,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory_mode": "elevenlabs_readonly",
        "endpoints": endpoints,
        "totals": totals,
        "safety": {
            "api_key_stored": False,
            "api_key_printed": False,
            "mutation_executed": False,
            "outbound_call_endpoint_called": False,
            "provider_egress_for_calls": False,
            "live_calls": False,
            "sanitized_values_only": True,
        },
    }


def build_private_inventory(account_label: str, results: list[EndpointResult]) -> dict[str, Any]:
    return {
        "account_label": account_label,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "private_inventory": True,
        "api_key_stored": False,
        "endpoints": [
            {
                "name": result.name,
                "path": result.path,
                "method": "GET",
                "status": result.status,
                "http_status": result.http_status,
                "response": result.private_response,
                "error_category": result.error_category,
            }
            for result in results
        ],
    }


def extract_phone_candidates_from_results(
    account_label: str, results: list[EndpointResult]
) -> list[dict[str, Any]]:
    if account_label not in {"old", "new"}:
        raise InventoryPolicyError("account label must be old or new")
    phone_result = next((result for result in results if result.name == "phone_numbers"), None)
    if phone_result is None:
        return []
    records = find_phone_candidate_records(phone_result.private_response)
    candidates: list[dict[str, Any]] = []
    for record in records:
        candidates.append(build_private_phone_candidate(record))
    return candidates


def find_phone_candidate_records(value: Any) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if "phone_number" in value or "phone_number_id" in value:
            records.append(value)
            return records
        for child in value.values():
            records.extend(find_phone_candidate_records(child))
    elif isinstance(value, list):
        for item in value:
            records.extend(find_phone_candidate_records(item))
    return records


def build_private_phone_candidate(record: dict[str, Any]) -> dict[str, Any]:
    assigned_agent = record.get("assigned_agent")
    provider_config = record.get("provider_config")
    return {
        "phone_number": _string_or_none(record.get("phone_number")),
        "phone_number_id": _string_or_none(record.get("phone_number_id")),
        "provider": _string_or_none(record.get("provider")) or "unknown",
        "label": _string_or_none(record.get("label")),
        "supports_inbound": _bool_or_none(record.get("supports_inbound")),
        "supports_outbound": _bool_or_none(record.get("supports_outbound")),
        "has_assigned_agent": isinstance(assigned_agent, dict) and bool(assigned_agent),
        "assigned_agent": assigned_agent if isinstance(assigned_agent, dict) else None,
        "has_inbound_trunk": bool(record.get("inbound_trunk")),
        "has_outbound_trunk": bool(record.get("outbound_trunk")),
        "provider_config": provider_config if isinstance(provider_config, dict) else None,
        "country_region_hint": country_region_hint(_string_or_none(record.get("phone_number"))),
    }


def build_private_candidate_inventory(
    account_label: str, candidates: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "account_label": account_label,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "private_phone_candidates": True,
        "api_key_stored": False,
        "candidate_count": len(candidates),
        "candidates": candidates,
    }


def build_sanitized_candidate_summary(
    account_label: str, candidates: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "account_label": account_label,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory_mode": "elevenlabs_phone_candidate_summary",
        "total_phone_candidates_count": len(candidates),
        "provider_type_counts": count_by(candidates, "provider"),
        "country_region_counts": count_by(candidates, "country_region_hint"),
        "agent_association_counts": count_agent_association(candidates),
        "inbound_support_counts": count_bool(candidates, "supports_inbound"),
        "outbound_support_counts": count_bool(candidates, "supports_outbound"),
        "trunk_presence_counts": count_trunk_presence(candidates),
        "safety": {
            "api_key_stored": False,
            "phone_numbers_exposed": False,
            "provider_ids_exposed": False,
            "agent_ids_exposed": False,
            "mutation_executed": False,
            "outbound_call_endpoint_called": False,
            "provider_egress_for_calls": False,
            "live_calls": False,
            "sanitized_values_only": True,
        },
    }


def count_by(candidates: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for candidate in candidates:
        value = candidate.get(key)
        label = str(value) if value not in {None, ""} else "unknown"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items()))


def count_bool(candidates: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts = {"true": 0, "false": 0, "unknown": 0}
    for candidate in candidates:
        value = candidate.get(key)
        if value is True:
            counts["true"] += 1
        elif value is False:
            counts["false"] += 1
        else:
            counts["unknown"] += 1
    return counts


def count_agent_association(candidates: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"assigned": 0, "unassigned": 0}
    for candidate in candidates:
        if candidate.get("has_assigned_agent"):
            counts["assigned"] += 1
        else:
            counts["unassigned"] += 1
    return counts


def count_trunk_presence(candidates: list[dict[str, Any]]) -> dict[str, int]:
    counts = {
        "inbound_and_outbound": 0,
        "inbound_only": 0,
        "outbound_only": 0,
        "none": 0,
    }
    for candidate in candidates:
        inbound = bool(candidate.get("has_inbound_trunk"))
        outbound = bool(candidate.get("has_outbound_trunk"))
        if inbound and outbound:
            counts["inbound_and_outbound"] += 1
        elif inbound:
            counts["inbound_only"] += 1
        elif outbound:
            counts["outbound_only"] += 1
        else:
            counts["none"] += 1
    return counts


def country_region_hint(phone_number: str | None) -> str:
    if not phone_number:
        return "unknown"
    compact = re.sub(r"[^\d+]", "", phone_number)
    prefix_map = (
        ("+" + "57", "country_code_57"),
        ("+" + "1", "country_code_1"),
        ("+" + "34", "country_code_34"),
        ("+" + "52", "country_code_52"),
    )
    for prefix, label in prefix_map:
        if compact.startswith(prefix):
            return label
    if compact.startswith("+"):
        return "other_international"
    return "unknown"


def sanitize_value(value: Any, *, parent_key: str = "") -> Any:
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, child in value.items():
            if SECRET_KEY_RE.search(str(key)):
                sanitized[key] = "SECRET_REDACTED"
            elif SIP_KEY_RE.search(str(key)):
                sanitized[key] = "VALUE_REDACTED"
            else:
                sanitized[key] = sanitize_value(child, parent_key=str(key))
        return sanitized
    if isinstance(value, list):
        return [sanitize_value(item, parent_key=parent_key) for item in value]
    if isinstance(value, str):
        return redact_string(value)
    return value


def redact_string(value: str) -> str:
    redacted = PHONE_RE.sub("PHONE_REDACTED", value)
    redacted = AGENT_ID_RE.sub("AGENT_ID_REDACTED", redacted)
    redacted = PHONE_ID_RE.sub("PHONE_NUMBER_ID_REDACTED", redacted)
    return redacted


def count_inventory_items(endpoint_name: str, response: Any) -> int:
    if endpoint_name == "agents" and isinstance(response, dict):
        return _count_list_field(response, "agents")
    if endpoint_name == "phone_numbers" and isinstance(response, dict):
        return _count_list_field(response, "phone_numbers")
    if isinstance(response, list):
        return len(response)
    if isinstance(response, dict):
        return 1
    return 0


def observed_keys(response: Any) -> tuple[str, ...]:
    keys: set[str] = set()
    if isinstance(response, dict):
        keys.update(str(key) for key in response.keys())
        for value in response.values():
            if isinstance(value, list):
                for item in value[:5]:
                    if isinstance(item, dict):
                        keys.update(str(key) for key in item.keys())
    elif isinstance(response, list):
        for item in response[:5]:
            if isinstance(item, dict):
                keys.update(str(key) for key in item.keys())
    return tuple(sorted(keys))


def safe_error_category(exc: Exception) -> str:
    if isinstance(exc, InventoryHttpError):
        if exc.status in {401, 403}:
            return "auth_failed"
        if exc.status == 404:
            return "endpoint_not_found"
        if exc.status == 429:
            return "rate_limited"
        if exc.status is not None:
            return "http_error"
    return "request_failed"


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _count_list_field(response: dict[str, Any], key: str) -> int:
    value = response.get(key)
    if isinstance(value, list):
        return len(value)
    return 0


def _string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _bool_or_none(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a no-secret ElevenLabs read-only inventory.")
    parser.add_argument("--account-label", choices=("old", "new"), required=True)
    parser.add_argument("--write-private-local", action="store_true")
    parser.add_argument("--sanitized-output", type=Path)
    parser.add_argument("--extract-phone-candidates", action="store_true")
    parser.add_argument("--private-candidates-output", type=Path)
    parser.add_argument("--sanitized-candidates-output", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    credential = getpass.getpass("Ingresa la API key de ElevenLabs para inventario solo lectura: ")
    sanitized = run_inventory(
        account_label=args.account_label,
        api_key=credential,
        client=UrllibReadonlyHttpClient(),
        write_private_local=args.write_private_local,
        sanitized_output=args.sanitized_output,
        extract_phone_candidates=args.extract_phone_candidates,
        private_candidates_output=args.private_candidates_output,
        sanitized_candidates_output=args.sanitized_candidates_output,
    )
    ok_count = sum(1 for endpoint in sanitized["endpoints"] if endpoint["status"] == "ok")
    print(
        "ELEVENLABS_READONLY_INVENTORY_COMPLETE "
        f"account_label={args.account_label} "
        f"endpoints_ok={ok_count} "
        "api_key_printed=false mutation_executed=false live_calls=false"
    )
    return 0
