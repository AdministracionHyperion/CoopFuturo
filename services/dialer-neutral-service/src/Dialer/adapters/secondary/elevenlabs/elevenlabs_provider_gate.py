"""Readiness gate for ElevenLabs provider adapters."""

from __future__ import annotations

from typing import Any, Optional

from core.domain.providers.elevenlabs_readiness import (
    ElevenLabsProviderMode,
    ElevenLabsProviderReadiness,
)
from core.domain.secrets import SecretResolutionSource
from core.ports.outbound.i_call_provider import CallResult, ICallProvider


class ElevenLabsProviderGateError(RuntimeError):
    """Raised before any provider egress can occur."""


class ElevenLabsProviderGate(ICallProvider):
    """Block ElevenLabs egress unless sanitized readiness explicitly allows it."""

    def __init__(
        self,
        provider: ICallProvider,
        readiness: ElevenLabsProviderReadiness,
    ) -> None:
        self._provider = provider
        self._readiness = readiness

    @property
    def readiness(self) -> ElevenLabsProviderReadiness:
        return self._readiness

    async def initiate_call(
        self,
        agent_id: str,
        phone_number_id: str,
        to_number: str,
        variables: Optional[dict[str, Any]] = None,
        custom_message: Optional[str] = None,
    ) -> CallResult:
        self._raise_if_blocked()
        return await self._provider.initiate_call(
            agent_id,
            phone_number_id,
            to_number,
            variables,
            custom_message,
        )

    async def get_agents(self) -> list[Any]:
        self._raise_if_blocked()
        return await self._provider.get_agents()

    async def get_phone_numbers(self) -> list[Any]:
        self._raise_if_blocked()
        return await self._provider.get_phone_numbers()

    async def import_phone_number(
        self,
        phone_number: str,
        label: str,
        outbound_trunk_config: Optional[dict] = None,
        inbound_trunk_config: Optional[dict] = None,
    ) -> Any:
        self._raise_if_blocked()
        return await self._provider.import_phone_number(
            phone_number=phone_number,
            label=label,
            outbound_trunk_config=outbound_trunk_config,
            inbound_trunk_config=inbound_trunk_config,
        )

    async def get_conversation_data(self, conversation_id: str) -> dict[str, Any]:
        self._raise_if_blocked()
        return await self._provider.get_conversation_data(conversation_id)

    def _raise_if_blocked(self) -> None:
        blockers = provider_invocation_blockers(self._readiness)
        if blockers:
            raise ElevenLabsProviderGateError(
                "ElevenLabs provider egress blocked by readiness gates"
            )


def provider_invocation_blockers(
    readiness: ElevenLabsProviderReadiness,
) -> list[str]:
    blockers = list(readiness.blockers)
    if readiness.provider_mode == ElevenLabsProviderMode.DISABLED:
        blockers.append("provider_mode_disabled")
    if not readiness.provider_egress_enabled:
        blockers.append("provider_egress_disabled")
    if not readiness.live_calls_enabled:
        blockers.append("live_calls_disabled")
    if not readiness.live_ready:
        blockers.append("live_ready_false")
    if readiness.resolver_mode == SecretResolutionSource.DISABLED:
        blockers.append("secret_ref_resolver_disabled")
    if not readiness.resolver_available:
        blockers.append("secret_ref_resolver_unavailable")
    if not readiness.required_refs_resolvable:
        blockers.append("required_secret_refs_not_resolvable")
    if readiness.secret_values_exposed:
        blockers.append("secret_values_exposed")
    if not readiness.api_key_ref_present:
        blockers.append("missing_elevenlabs_api_key_ref")
    if not readiness.agent_ref_present:
        blockers.append("missing_elevenlabs_agent_ref")
    if not readiness.phone_number_ref_present:
        blockers.append("missing_elevenlabs_phone_number_ref")
    if not readiness.webhook_secret_ref_present:
        blockers.append("missing_elevenlabs_webhook_secret_ref")
    if not readiness.sip_trunk_ref_present:
        blockers.append("missing_sip_trunk_ref")
    return _dedupe(blockers)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
