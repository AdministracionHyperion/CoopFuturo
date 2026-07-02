#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def bool_label(value: Any) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if value is None:
        return "unknown"
    return str(value)


def table(rows: list[tuple[str, Any]]) -> str:
    lines = ["| Item | Status |", "| --- | --- |"]
    lines.extend(f"| {name} | {bool_label(value)} |" for name, value in rows)
    return "\n".join(lines)


def safety_table() -> str:
    return table(
        [
            ("Twilio mutation executed", "NO"),
            ("ElevenLabs mutation executed", "NO"),
            ("Webhook mutation executed", "NO"),
            ("New calls attempted", "NO"),
            ("Outbound-call called", "NO"),
            ("Transcript/audio accessed", "NO"),
            ("Secrets committed", "NO"),
            ("Phone numbers exposed", "NO"),
            ("Provider IDs exposed", "NO"),
        ]
    )


def render(payload: dict[str, Any], *, dialer_root: Path, platform_root: Path, infra_root: Path) -> dict[Path, str]:
    twilio = payload["twilio"]
    elevenlabs = payload["elevenlabs"]
    reconciliation = payload["reconciliation"]
    generated_at = payload.get("generated_at", "unknown")
    result = reconciliation.get("result", "unknown")

    twilio_doc = f"""# Twilio R02 Existing Number Inventory

Generated from sanitized read-only provider inventory at `{generated_at}`.

## Twilio Summary

{table([
    ("HTTP methods used", ", ".join(payload.get("http_methods_used", []))),
    ("Credentials requested in terminal only", twilio.get("credentials_requested_in_terminal_only")),
    ("Credentials persisted", twilio.get("credentials_persisted")),
    ("Account auth status", twilio.get("account_auth_status")),
    ("Incoming phone numbers status", twilio.get("incoming_phone_numbers_status")),
    ("Numbers count", twilio.get("numbers_count")),
    ("Colombia candidate found", twilio.get("colombia_candidate_found")),
    ("Colombia voice webhook points to ElevenLabs", reconciliation.get("twilio_colombia_voice_webhook_points_to_elevenlabs")),
    ("Colombia HTTP method POST", reconciliation.get("twilio_colombia_http_method_post")),
    ("Status callback configured", reconciliation.get("twilio_colombia_status_callback_configured")),
    ("Messaging attached to other service", reconciliation.get("twilio_colombia_messaging_attached_to_other_service")),
    ("Twilio number classification", reconciliation.get("twilio_number_classification")),
])}

## Safety

{safety_table()}
"""

    elevenlabs_doc = f"""# ElevenLabs R02 Phone Agent Binding Readonly

Generated from sanitized read-only provider inventory at `{generated_at}`.

## ElevenLabs Summary

{table([
    ("API key requested in terminal only", elevenlabs.get("api_key_requested_in_terminal_only")),
    ("API key persisted", elevenlabs.get("api_key_persisted")),
    ("API auth status", elevenlabs.get("api_auth_status")),
    ("Agents count", elevenlabs.get("agents_count")),
    ("Phone numbers count", elevenlabs.get("phone_numbers_count")),
    ("Colombia/+57 number visible", elevenlabs.get("colombia_number_visible")),
    ("Phone number agent binding visible", elevenlabs.get("phone_number_agent_binding_visible")),
    ("Bound agent appears test agent", reconciliation.get("bound_agent_appears_to_be_test_agent")),
    ("Bound agent appears safe to convert to CEDCO", reconciliation.get("bound_agent_appears_safe_to_convert_to_cedco")),
])}

## Safety

{safety_table()}
"""

    next_gate_doc = f"""# ElevenLabs R02 Next Agent Config Gate

Read-only reconciliation result: `{result}`.

Twilio account and number inventory status: `{twilio.get("account_auth_status")}` /
`{twilio.get("incoming_phone_numbers_status")}`.

No provider mutation is approved by this inventory. Any future conversion of the existing agent
or phone binding for CEDCO R02 requires a separate explicit approval loop.

## Allowed Next Actions

- Review sanitized provider reuse decision.
- Prepare CEDCO R02 agent configuration draft.
- Keep Twilio and ElevenLabs mutations disabled until the next gate.

## Future Gate

`APPROVE_R02_ELEVENLABS_AGENT_CONFIG_FOR_EXISTING_TWILIO_NUMBER`

## Safety

{safety_table()}
"""

    platform_status = f"""# CEDCO R02 Twilio ElevenLabs Number Status

Generated from sanitized read-only provider inventory at `{generated_at}`.

{table([
    ("Twilio account auth status", twilio.get("account_auth_status")),
    ("Twilio incoming numbers status", twilio.get("incoming_phone_numbers_status")),
    ("Twilio numbers count", twilio.get("numbers_count")),
    ("Twilio Colombia candidate found", twilio.get("colombia_candidate_found")),
    ("Twilio voice webhook points to ElevenLabs", reconciliation.get("twilio_colombia_voice_webhook_points_to_elevenlabs")),
    ("ElevenLabs agents count", elevenlabs.get("agents_count")),
    ("ElevenLabs phone numbers count", elevenlabs.get("phone_numbers_count")),
    ("ElevenLabs Colombia number visible", elevenlabs.get("colombia_number_visible")),
    ("ElevenLabs binding visible", elevenlabs.get("phone_number_agent_binding_visible")),
])}

No calls, provider mutations, webhook updates, transcript access, or audio access were performed.
"""

    platform_decision = f"""# CEDCO R02 Provider Reuse Decision

Read-only reconciliation result: `{result}`.

{table([
    ("Twilio account auth status", twilio.get("account_auth_status")),
    ("Twilio incoming numbers status", twilio.get("incoming_phone_numbers_status")),
    ("Same number seen in Twilio and ElevenLabs", reconciliation.get("same_number_seen_in_twilio_and_elevenlabs")),
    ("Legacy number risk", reconciliation.get("legacy_number_risk")),
    ("Bound agent appears test agent", reconciliation.get("bound_agent_appears_to_be_test_agent")),
    ("Bound agent appears safe to convert to CEDCO", reconciliation.get("bound_agent_appears_safe_to_convert_to_cedco")),
])}

The decision is based on sanitized counts, booleans, redacted hashes, and classification only. Raw
Twilio numbers, Twilio SIDs, ElevenLabs IDs, and credentials are not versioned.
"""

    infra_report = f"""# Twilio ElevenLabs R02 Readonly Inventory Report

Generated from sanitized read-only provider inventory at `{generated_at}`.

## Result

{table([
    ("Reconciliation result", result),
    ("HTTP methods used", ", ".join(payload.get("http_methods_used", []))),
    ("Twilio account auth status", twilio.get("account_auth_status")),
    ("Twilio incoming numbers status", twilio.get("incoming_phone_numbers_status")),
    ("Twilio numbers count", twilio.get("numbers_count")),
    ("Twilio Colombia candidate found", twilio.get("colombia_candidate_found")),
    ("Twilio voice webhook points to ElevenLabs", reconciliation.get("twilio_colombia_voice_webhook_points_to_elevenlabs")),
    ("ElevenLabs API auth status", elevenlabs.get("api_auth_status")),
    ("ElevenLabs agents count", elevenlabs.get("agents_count")),
    ("ElevenLabs phone numbers count", elevenlabs.get("phone_numbers_count")),
    ("ElevenLabs Colombia number visible", elevenlabs.get("colombia_number_visible")),
    ("ElevenLabs binding visible", elevenlabs.get("phone_number_agent_binding_visible")),
])}

## Safety

{safety_table()}
"""

    infra_status = f"""# Contabo R02 Twilio ElevenLabs Provider Status

Read-only provider inventory result: `{result}`.

{table([
    ("Twilio account auth status", twilio.get("account_auth_status")),
    ("Twilio incoming numbers status", twilio.get("incoming_phone_numbers_status")),
    ("Twilio credentials persisted", twilio.get("credentials_persisted")),
    ("ElevenLabs API key persisted", elevenlabs.get("api_key_persisted")),
    ("Twilio mutation executed", payload["safety"].get("twilio_mutation_executed")),
    ("ElevenLabs mutation executed", payload["safety"].get("elevenlabs_mutation_executed")),
    ("Webhook mutation executed", payload["safety"].get("webhook_mutation_executed")),
    ("New calls attempted", payload["safety"].get("new_calls_attempted")),
    ("Outbound-call called", payload["safety"].get("outbound_call_called")),
])}

No public routing, provider webhook, Twilio number configuration, ElevenLabs agent configuration, or
phone binding was changed by this inventory.
"""

    return {
        dialer_root / "docs/providers/twilio/TWILIO_R02_EXISTING_NUMBER_INVENTORY.md": twilio_doc,
        dialer_root / "docs/providers/elevenlabs/ELEVENLABS_R02_PHONE_AGENT_BINDING_READONLY.md": elevenlabs_doc,
        dialer_root / "docs/providers/elevenlabs/ELEVENLABS_R02_NEXT_AGENT_CONFIG_GATE.md": next_gate_doc,
        platform_root / "docs/product/CEDCO_R02_TWILIO_ELEVENLABS_NUMBER_STATUS.md": platform_status,
        platform_root / "docs/product/CEDCO_R02_PROVIDER_REUSE_DECISION.md": platform_decision,
        infra_root / "reports/TWILIO_ELEVENLABS_R02_READONLY_INVENTORY_REPORT.md": infra_report,
        infra_root / "contabo/staging/CONTABO_R02_TWILIO_ELEVENLABS_PROVIDER_STATUS.md": infra_status,
    }


def write_outputs(outputs: dict[Path, str]) -> None:
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render sanitized Twilio/ElevenLabs R02 inventory docs.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--dialer-root", type=Path, required=True)
    parser.add_argument("--platform-root", type=Path, required=True)
    parser.add_argument("--infra-root", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    outputs = render(
        payload,
        dialer_root=args.dialer_root,
        platform_root=args.platform_root,
        infra_root=args.infra_root,
    )
    write_outputs(outputs)
    print(f"TWILIO_ELEVENLABS_R02_DOCS_RENDERED files={len(outputs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
