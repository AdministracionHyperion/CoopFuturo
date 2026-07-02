"""Project-neutral inbound call boundary for synthetic readiness.

This module does not connect to Twilio, PBX, ElevenLabs, SIP, or any live
provider. It models a reusable inbound contract that each project can configure
through tenant/project refs instead of hard-coding customer names in the dialer
core.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol

from .post_call import (
    InMemoryWebhookIdempotencyStore,
    InMemoryWebhookReplayGuard,
    build_synthetic_webhook_signature,
    canonical_body,
    verify_synthetic_webhook_signature,
)
from .security.redaction import hash_phone, safe_provider_ref, sanitize_log_metadata

InboundProviderName = Literal["voice_provider_synthetic", "telephony_gateway_synthetic"]
InboundRouteDecision = Literal[
    "route_to_ai",
    "route_to_human",
    "route_to_queue",
    "missed_call",
    "invalid",
]


@dataclass(frozen=True, slots=True)
class InboundCallEvent:
    provider: InboundProviderName
    event_id_hash: str
    idempotency_key_hash: str
    decision: InboundRouteDecision
    caller_ref: str
    callee_ref: str
    provider_ref: str
    intent: str
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class InboundProcessingResult:
    accepted: bool
    reason: str
    replayed: bool = False
    conflict: bool = False
    event: InboundCallEvent | None = None


@dataclass(frozen=True, slots=True)
class ProjectInboundEventContract:
    tenant_ref: str
    project_ref: str
    event_ref: str
    source: InboundProviderName
    route_decision: InboundRouteDecision
    caller_ref_present: bool
    callee_ref_present: bool
    provider_ref_present: bool
    provider_egress_enabled: bool
    live_calls_enabled: bool


@dataclass(frozen=True, slots=True)
class ProjectHandoffDecisionContract:
    decision_ref: str
    route_decision: Literal["ai", "human", "queue", "missed", "invalid"]
    target_ref: str | None
    transfer_to_number_enabled: bool
    reason: str


@dataclass(frozen=True, slots=True)
class ProjectIntentContract:
    intent_ref: str
    action_requested: bool
    service_ref: str | None
    site_ref: str | None
    lookup_required: bool
    action_allowed: bool


@dataclass(frozen=True, slots=True)
class ProjectAgentToolEventContract:
    tool_ref: str
    tool_name: Literal[
        "answer_from_knowledge",
        "check_availability",
        "create_case",
        "transfer_to_human",
        "create_followup_task",
    ]
    allowed: bool
    provider_egress_enabled: bool
    live_calls_enabled: bool


@dataclass(frozen=True, slots=True)
class HandoffTarget:
    target_ref: str
    target_type: Literal["human_queue", "routing_queue", "external_inbound"]
    enabled: bool


class HandoffTargetResolver:
    def __init__(self, targets: list[HandoffTarget] | None = None) -> None:
        self._targets = targets or [
            HandoffTarget("human-queue-default", "human_queue", True),
            HandoffTarget("routing-queue-default", "routing_queue", True),
        ]

    def resolve(self, decision: InboundRouteDecision) -> ProjectHandoffDecisionContract:
        if decision == "route_to_human":
            target = self._first_enabled("human_queue")
            return ProjectHandoffDecisionContract(
                decision_ref="handoff-human",
                route_decision="human",
                target_ref=target.target_ref if target else None,
                transfer_to_number_enabled=False,
                reason="human_handoff_requested",
            )
        if decision == "route_to_queue":
            target = self._first_enabled("routing_queue")
            return ProjectHandoffDecisionContract(
                decision_ref="handoff-queue",
                route_decision="queue",
                target_ref=target.target_ref if target else None,
                transfer_to_number_enabled=False,
                reason="queue_route_requested",
            )
        if decision == "missed_call":
            return ProjectHandoffDecisionContract(
                decision_ref="handoff-missed",
                route_decision="missed",
                target_ref=None,
                transfer_to_number_enabled=False,
                reason="missed_call",
            )
        if decision == "route_to_ai":
            return ProjectHandoffDecisionContract(
                decision_ref="handoff-ai",
                route_decision="ai",
                target_ref=None,
                transfer_to_number_enabled=False,
                reason="ai_route_allowed",
            )
        return ProjectHandoffDecisionContract(
            decision_ref="handoff-invalid",
            route_decision="invalid",
            target_ref=None,
            transfer_to_number_enabled=False,
            reason="invalid_route",
        )

    def _first_enabled(self, target_type: HandoffTarget["target_type"]) -> HandoffTarget | None:
        return next(
            (target for target in self._targets if target.enabled and target.target_type == target_type),
            None,
        )


class InboundProviderPort(Protocol):
    provider_name: InboundProviderName

    def normalize(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return provider-neutral metadata without contacting real providers."""


class VoiceProviderInboundAdapter:
    provider_name: InboundProviderName = "voice_provider_synthetic"

    def normalize(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "event_id": str(payload.get("event_id", "")),
            "idempotency_key": str(payload.get("idempotency_key", "")),
            "caller": payload.get("from") or payload.get("caller"),
            "callee": payload.get("to") or payload.get("callee"),
            "provider_id": payload.get("provider_call_id") or payload.get("provider_id"),
            "status": payload.get("call_status") or payload.get("status"),
            "intent": payload.get("intent") or "unknown",
            "handoff_requested": bool(payload.get("handoff_requested", False)),
            "queue_requested": bool(payload.get("queue_requested", False)),
        }


class TelephonyGatewayInboundAdapter:
    provider_name: InboundProviderName = "telephony_gateway_synthetic"

    def normalize(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "event_id": str(payload.get("event_id", "")),
            "idempotency_key": str(payload.get("idempotency_key", "")),
            "caller": payload.get("caller"),
            "callee": payload.get("extension") or payload.get("callee"),
            "provider_id": payload.get("gateway_call_id") or payload.get("provider_id"),
            "status": payload.get("status"),
            "intent": payload.get("intent") or "unknown",
            "handoff_requested": bool(payload.get("handoff_requested", False)),
            "queue_requested": bool(payload.get("queue_requested", True)),
        }


@dataclass(frozen=True, slots=True)
class HumanHandoffPolicy:
    enabled: bool = True
    queue_fallback_enabled: bool = True
    transfer_to_number_enabled: bool = False

    def decide(self, normalized: dict[str, Any]) -> InboundRouteDecision:
        if normalized.get("status") in {"missed", "no_answer"}:
            return "missed_call"
        if normalized.get("queue_requested") and self.queue_fallback_enabled:
            return "route_to_queue"
        if normalized.get("handoff_requested") and self.enabled:
            return "route_to_human"
        if str(normalized.get("intent", "")).strip() in {"appointment", "knowledge", "support"}:
            return "route_to_ai"
        return "invalid"


@dataclass(frozen=True, slots=True)
class TransferToNumberPolicy:
    enabled: bool = False
    target_ref_present: bool = False

    def validate(self) -> tuple[bool, str]:
        if self.enabled:
            return False, "transfer_to_number_disabled_until_approval"
        return True, "transfer_to_number_blocked"


@dataclass(frozen=True, slots=True)
class RuntimeInvariant:
    provider_egress_enabled: bool = False
    live_calls_enabled: bool = False
    outbound_call_enabled: bool = False

    def validate(self) -> tuple[bool, str]:
        if self.provider_egress_enabled:
            return False, "provider_egress_must_remain_disabled"
        if self.live_calls_enabled:
            return False, "live_calls_must_remain_disabled"
        if self.outbound_call_enabled:
            return False, "outbound_call_must_remain_disabled"
        return True, "runtime_safe"


class InboundEventSanitizer:
    def sanitize(
        self,
        normalized: dict[str, Any],
        *,
        decision: InboundRouteDecision,
    ) -> InboundCallEvent:
        event_id = str(normalized.get("event_id", ""))
        idempotency_key = str(normalized.get("idempotency_key", ""))
        caller = str(normalized.get("caller", ""))
        callee = str(normalized.get("callee", ""))
        provider_id = str(normalized.get("provider_id", ""))
        metadata = sanitize_log_metadata(
            {
                "status": normalized.get("status"),
                "intent": normalized.get("intent"),
                "provider": normalized.get("provider"),
                "handoff_requested": bool(normalized.get("handoff_requested", False)),
                "queue_requested": bool(normalized.get("queue_requested", False)),
                "provider_egress_enabled": False,
                "live_calls_enabled": False,
            }
        )
        return InboundCallEvent(
            provider=normalized["provider"],
            event_id_hash=safe_provider_ref(event_id),
            idempotency_key_hash=safe_provider_ref(idempotency_key),
            decision=decision,
            caller_ref=hash_phone(caller),
            callee_ref=hash_phone(callee),
            provider_ref=safe_provider_ref(provider_id),
            intent=str(normalized.get("intent", "unknown")),
            metadata=metadata,
        )


class InboundRoutingPolicy:
    def __init__(
        self,
        *,
        signing_material: str,
        handoff_policy: HumanHandoffPolicy | None = None,
        replay_guard: InMemoryWebhookReplayGuard | None = None,
        idempotency_store: InMemoryWebhookIdempotencyStore | None = None,
        sanitizer: InboundEventSanitizer | None = None,
    ) -> None:
        self._signing_material = signing_material
        self._handoff_policy = handoff_policy or HumanHandoffPolicy()
        self._replay_guard = replay_guard or InMemoryWebhookReplayGuard()
        self._idempotency_store = idempotency_store or InMemoryWebhookIdempotencyStore()
        self._sanitizer = sanitizer or InboundEventSanitizer()

    def process(
        self,
        payload: dict[str, Any],
        *,
        adapter: InboundProviderPort,
        signature_header: str | None,
        now: int | None = None,
    ) -> InboundProcessingResult:
        signature = verify_synthetic_webhook_signature(
            canonical_body(payload),
            signature_header,
            signing_material=self._signing_material,
            now=now,
        )
        if not signature.accepted:
            return InboundProcessingResult(False, signature.reason)

        normalized = adapter.normalize(payload)
        idempotency_key = str(normalized.get("idempotency_key", ""))
        if not idempotency_key.strip():
            return InboundProcessingResult(False, "missing_idempotency_key")

        decision = self._handoff_policy.decide(normalized)
        event = self._sanitizer.sanitize(normalized, decision=decision)
        response = {
            "decision": event.decision,
            "event_id_hash": event.event_id_hash,
            "caller_ref": event.caller_ref,
            "provider_ref": event.provider_ref,
            "metadata": event.metadata,
        }
        idem = self._idempotency_store.claim(
            idempotency_key=idempotency_key,
            request_payload=payload,
            response=response,
        )
        if not idem.accepted:
            return InboundProcessingResult(False, idem.reason, conflict=idem.conflict)
        if idem.replayed:
            return InboundProcessingResult(True, idem.reason, replayed=True, event=event)

        replay = self._replay_guard.claim_event(str(normalized.get("event_id", "")))
        if not replay.accepted:
            return InboundProcessingResult(False, replay.reason)

        return InboundProcessingResult(True, "accepted", event=event)


class ProjectInboundSimulator:
    def __init__(
        self,
        *,
        tenant_ref: str,
        project_ref: str,
        signing_material: str,
        now: int,
        runtime: RuntimeInvariant | None = None,
        target_resolver: HandoffTargetResolver | None = None,
    ) -> None:
        self._tenant_ref = tenant_ref
        self._project_ref = project_ref
        self._policy = InboundRoutingPolicy(signing_material=signing_material)
        self._signing_material = signing_material
        self._now = now
        self._runtime = runtime or RuntimeInvariant()
        self._target_resolver = target_resolver or HandoffTargetResolver()

    def run_voice_provider(self) -> dict[str, Any]:
        payload = build_synthetic_voice_provider_inbound_payload()
        return self._run(payload, VoiceProviderInboundAdapter())

    def run_gateway(self) -> dict[str, Any]:
        payload = build_synthetic_gateway_inbound_payload()
        return self._run(payload, TelephonyGatewayInboundAdapter())

    def _run(self, payload: dict[str, Any], adapter: InboundProviderPort) -> dict[str, Any]:
        runtime_ok, runtime_reason = self._runtime.validate()
        if not runtime_ok:
            return {
                "accepted": False,
                "reason": runtime_reason,
                "provider_egress_enabled": self._runtime.provider_egress_enabled,
                "live_calls_enabled": self._runtime.live_calls_enabled,
                "outbound_call_enabled": self._runtime.outbound_call_enabled,
            }
        result = self._policy.process(
            payload,
            adapter=adapter,
            signature_header=build_synthetic_webhook_signature(
                canonical_body(payload),
                signing_material=self._signing_material,
                timestamp=self._now,
            ),
            now=self._now,
        )
        if not result.event:
            return {"accepted": result.accepted, "reason": result.reason}
        handoff = self._target_resolver.resolve(result.event.decision)
        return {
            "accepted": result.accepted,
            "reason": result.reason,
            "source": result.event.provider,
            "route_decision": result.event.decision,
            "platform_contract": build_platform_inbound_contract(
                self._tenant_ref,
                self._project_ref,
                result.event,
            ),
            "handoff_decision": handoff,
            "intent_contract": build_project_intent_contract(result.event),
            "agent_tool_events": build_agent_tool_contracts(),
            "provider_egress_enabled": False,
            "live_calls_enabled": False,
            "outbound_call_called": False,
        }


def build_platform_inbound_contract(
    tenant_ref: str,
    project_ref: str,
    event: InboundCallEvent,
) -> ProjectInboundEventContract:
    return ProjectInboundEventContract(
        tenant_ref=tenant_ref,
        project_ref=project_ref,
        event_ref=event.event_id_hash,
        source=event.provider,
        route_decision=event.decision,
        caller_ref_present=bool(event.caller_ref),
        callee_ref_present=bool(event.callee_ref),
        provider_ref_present=bool(event.provider_ref),
        provider_egress_enabled=False,
        live_calls_enabled=False,
    )


def build_project_intent_contract(event: InboundCallEvent) -> ProjectIntentContract:
    action_requested = event.intent in {"appointment", "scheduling", "support"}
    return ProjectIntentContract(
        intent_ref=safe_provider_ref(event.intent),
        action_requested=action_requested,
        service_ref="project-service-default" if action_requested else None,
        site_ref="project-site-default" if action_requested else None,
        lookup_required=action_requested,
        action_allowed=action_requested,
    )


def build_agent_tool_contracts() -> list[ProjectAgentToolEventContract]:
    return [
        ProjectAgentToolEventContract("tool-knowledge", "answer_from_knowledge", True, False, False),
        ProjectAgentToolEventContract("tool-availability", "check_availability", True, False, False),
        ProjectAgentToolEventContract("tool-case", "create_case", True, False, False),
        ProjectAgentToolEventContract("tool-handoff", "transfer_to_human", True, False, False),
        ProjectAgentToolEventContract("tool-followup", "create_followup_task", True, False, False),
    ]


def build_synthetic_voice_provider_inbound_payload() -> dict[str, Any]:
    return {
        "event_id": "voice-provider-inbound-test-event",
        "idempotency_key": "voice-provider-inbound-test-idempotency",
        "from": "[PHONE_REDACTED]",
        "to": "[PHONE_REDACTED]",
        "provider_call_id": "voice-provider-call-safe-ref",
        "call_status": "ringing",
        "intent": "support",
        "handoff_requested": False,
        "queue_requested": False,
    }


def build_synthetic_gateway_inbound_payload() -> dict[str, Any]:
    return {
        "event_id": "gateway-inbound-test-event",
        "idempotency_key": "gateway-inbound-test-idempotency",
        "caller": "[PHONE_REDACTED]",
        "extension": "human-handoff-queue",
        "gateway_call_id": "gateway-call-safe-ref",
        "status": "routing",
        "intent": "handoff",
        "handoff_requested": True,
        "queue_requested": True,
    }
