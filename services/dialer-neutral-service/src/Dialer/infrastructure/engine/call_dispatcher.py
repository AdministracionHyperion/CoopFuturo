"""CallDispatcher — Motor async principal.

Target: 1M calls/dia en ventana Colombia (12h L-V, 7h Sab).
Asyncio puro. Circuit breaker integrado. Backpressure automatico.
Respeta jitter_ms del ASR antes de despachar a ElevenLabs.
Integra compliance Colombia (Ley 2300) y DNC checker.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator

from core.domain.entities.call import Call
from core.domain.security.redaction import hash_phone, redact_sensitive, safe_provider_ref
from core.ports.outbound.i_call_provider import ICallProvider
from core.ports.outbound.i_call_repository import ICallRepository
from core.ports.outbound.i_number_rotation import INumberRotation
from infrastructure.compliance.colombia_validator import ColombiaComplianceValidator
from infrastructure.compliance.dnc_checker import DNCChecker
from infrastructure.engine.backpressure import BackpressureController
from infrastructure.engine.circuit_breaker import CircuitBreaker
from infrastructure.engine.rate_limiter import TokenBucketRateLimiter
from infrastructure.engine.worker_pool import DispatcherStats

logger = logging.getLogger(__name__)


class CallDispatcher:
    def __init__(
        self,
        call_provider: ICallProvider,
        number_rotator: INumberRotation,
        call_repo: ICallRepository,
        rate_limiter: TokenBucketRateLimiter,
        circuit_breaker: CircuitBreaker,
        backpressure: BackpressureController,
        scheduler: Any,
        compliance: ColombiaComplianceValidator,
        contact_repo: Any = None,
        dnc_checker: DNCChecker | None = None,
        retry_manager: Any = None,
        event_bus: Any = None,
        dlq: Any = None,
    ):
        self._provider = call_provider
        self._rotator = number_rotator
        self._repo = call_repo
        self._rate_limiter = rate_limiter
        self._circuit_breaker = circuit_breaker
        self._backpressure = backpressure
        self._scheduler = scheduler
        self._compliance = compliance
        self._contact_repo = contact_repo
        self._dnc = dnc_checker
        self._retry_manager = retry_manager
        self._event_bus = event_bus
        self._dlq = dlq
        self._active_calls: dict[int, asyncio.Task] = {}
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=100_000)
        self._stats = DispatcherStats()
        self._running = False
        self._paused = False

    @property
    def stats(self) -> DispatcherStats:
        return self._stats

    @property
    def is_running(self) -> bool:
        return self._running

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    def stop(self) -> None:
        self._running = False

    async def run(self, campaign: Any, contacts: AsyncIterator) -> None:
        """Loop principal. Consume contactos y despacha llamadas al CPS correcto."""
        self._running = True
        self._paused = False

        try:
            async with asyncio.TaskGroup() as tg:
                tg.create_task(self._producer(contacts))
                tg.create_task(self._consumer(campaign))
                tg.create_task(self._stats_reporter())
                tg.create_task(self._repo.start_flush_loop())
                if self._retry_manager:
                    tg.create_task(self._retry_consumer(campaign))
        except* Exception as eg:
            for exc in eg.exceptions:
                logger.error("Dispatcher task failed: %s", exc)
        finally:
            self._running = False
            await self._repo.flush()

    async def _producer(self, contacts: AsyncIterator) -> None:
        """Lee contactos y los encola. Aplica backpressure."""
        async for contact in contacts:
            if not self._running:
                break
            while self._paused:
                await asyncio.sleep(0.5)

            self._backpressure.update_depth(self._queue.qsize())
            if self._backpressure.is_overloaded():
                await self._backpressure.wait_for_capacity()

            await self._queue.put(contact)
            self._stats.total_contacts += 1

    async def _consumer(self, campaign: Any) -> None:
        """Consume cola al CPS indicado por el scheduler."""
        while self._running:
            while self._paused:
                await asyncio.sleep(0.5)

            target_cps = self._scheduler.get_current_cps()
            self._stats.current_cps = target_cps
            interval = 1.0 / target_cps if target_cps > 0 else 1.0

            try:
                contact = await asyncio.wait_for(self._queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            phone = contact.phone_e164 if hasattr(contact, "phone_e164") else str(contact.phone)

            # Verificar compliance Colombia (Ley 2300)
            can_call, reason = self._compliance.is_callable_now(phone)
            if not can_call:
                self._stats.compliance_skipped += 1
                logger.info("Compliance skip: phone_hash=%s reason=%s", hash_phone(phone), reason)
                await self._repo.mark_compliance_skip(contact)
                continue

            # Verificar DNC
            if self._dnc and self._dnc.is_dnc(phone):
                self._stats.compliance_skipped += 1
                logger.info("DNC skip: phone_hash=%s", hash_phone(phone))
                await self._repo.mark_compliance_skip(contact)
                continue

            # Verificar limite semanal (max 2 por semana por numero)
            if self._compliance._repo:
                weekly_ok, count = await self._compliance.check_weekly_limit(phone)
                if not weekly_ok:
                    self._stats.compliance_skipped += 1
                    logger.info(
                        "Weekly limit skip: phone_hash=%s count=%d",
                        hash_phone(phone), count,
                    )
                    continue

            if self._circuit_breaker.is_open():
                await asyncio.sleep(0.5)
                await self._queue.put(contact)
                continue

            await self._rate_limiter.acquire()

            task = asyncio.create_task(self._dispatch_call(contact, campaign))
            self._active_calls[id(task)] = task
            task.add_done_callback(lambda t: self._active_calls.pop(id(t), None))

            await asyncio.sleep(interval)

    async def _retry_consumer(self, campaign: Any) -> None:
        """Procesa reintentos programados por el RetryManager."""
        if not self._retry_manager:
            return
        while self._running:
            contact = await self._retry_manager.get_next_retry()
            if contact is None:
                await asyncio.sleep(1.0)
                continue
            phone = contact.phone_e164 if hasattr(contact, "phone_e164") else str(contact.phone)
            can_call, _ = self._compliance.is_callable_now(phone)
            if not can_call:
                await self._retry_manager.reschedule_next_window(contact)
                continue
            await self._rate_limiter.acquire()
            task = asyncio.create_task(self._dispatch_call(contact, campaign, is_retry=True))
            self._active_calls[id(task)] = task
            task.add_done_callback(lambda t: self._active_calls.pop(id(t), None))

    async def _claim_contact_for_dispatch(self, contact: Any, campaign: Any) -> bool:
        """Atomically claim a contact before provider or rotator egress."""
        contact_id = getattr(contact, "id", None)
        campaign_id = (
            getattr(contact, "campaign_id", None)
            or getattr(campaign, "id", None)
        )

        if not contact_id or not campaign_id:
            logger.error(
                "Atomic contact claim unavailable: contact_id=%s campaign_id=%s",
                contact_id,
                campaign_id,
            )
            self._stats.record_failed()
            return False

        if not self._contact_repo or not hasattr(
            self._contact_repo,
            "claim_contact_for_dispatch",
        ):
            logger.error(
                "Atomic contact claim repository unavailable: contact_id=%s campaign_id=%s",
                contact_id,
                campaign_id,
            )
            self._stats.record_failed()
            return False

        try:
            claimed = await self._contact_repo.claim_contact_for_dispatch(
                int(contact_id),
                campaign_id=str(campaign_id),
                expected_status="pending",
                next_status="dispatching",
            )
        except Exception as exc:  # noqa: BLE001 - fail closed before provider egress
            logger.error(
                "Atomic contact claim failed: contact_id=%s campaign_id=%s error=%s",
                contact_id,
                campaign_id,
                redact_sensitive(str(exc)),
            )
            self._stats.record_failed()
            return False

        if not claimed:
            logger.info(
                "Contact dispatch skipped after failed claim: "
                "contact_id=%s campaign_id=%s reason=not_pending_or_already_claimed",
                contact_id,
                campaign_id,
            )
            return False

        return True

    async def _dispatch_call(self, contact: Any, campaign: Any, is_retry: bool = False) -> None:
        """Despacha UNA llamada. Maneja errores, retries, y registro."""
        if not await self._claim_contact_for_dispatch(contact, campaign):
            return

        call = Call.create(contact, campaign)
        await self._repo.buffer_call(call)

        try:
            phone = contact.phone_e164 if hasattr(contact, "phone_e164") else str(contact.phone)
            region = getattr(contact, "state", None)

            selection = await self._rotator.get_optimal_number(
                agent_id=campaign.agent_id,
                destination=phone,
                region=region,
            )

            if selection.jitter_ms > 0:
                await asyncio.sleep(selection.jitter_ms / 1000)

            # Merge first_name as 'nombre' if present
            variables_payload = getattr(contact, "dynamic_vars", None) or {}
            if getattr(contact, "first_name", None):
                variables_payload = dict(variables_payload)
                variables_payload["nombre"] = contact.first_name

            result = await self._provider.initiate_call(
                agent_id=campaign.agent_id,
                phone_number_id=selection.ddi.phone_number_id,
                to_number=phone,
                variables=variables_payload,
            )

            call.mark_initiated(result.conversation_id or "", selection.ddi)
            await self._repo.update(call)
            self._circuit_breaker.record_success()
            self._stats.record_dispatched()

            if self._event_bus:
                from core.domain.events import CallInitiated
                await self._event_bus.publish(CallInitiated(
                    call_id=call.id, campaign_id=call.campaign_id,
                    conversation_id=result.conversation_id or "",
                    phone_to=phone, ddi_number_id=selection.ddi.phone_number_id,
                    agent_id=campaign.agent_id,
                ))

        except Exception as e:
            # Log BEFORE the repo update so we can still see what went
            # wrong even if the update also fails. ``logger.exception``
            # captures the full traceback for upstream diagnostics.
            logger.error(
                "dispatch_call failed phone_hash=%s agent_ref=%s error=%s",
                hash_phone(getattr(contact, "phone_e164", getattr(contact, "phone", "?"))),
                safe_provider_ref(getattr(campaign, "agent_id", "?")),
                redact_sensitive(str(e)),
            )
            call.mark_failed(str(e))
            try:
                await self._repo.update(call)
            except Exception:
                logger.exception("Failed to update call record after error")

            self._circuit_breaker.record_failure()
            self._stats.record_failed()

            # Enviar a DLQ si se agotaron reintentos
            if self._dlq:
                attempts = getattr(contact, "attempts", 0)
                await self._dlq.enqueue(
                    call_id=call.id,
                    reason=str(e),
                    metadata={"phone": str(contact.phone if hasattr(contact, "phone") else ""), "attempts": attempts},
                )

    async def _stats_reporter(self) -> None:
        """Reporta estadisticas cada 5 segundos."""
        while self._running:
            await asyncio.sleep(5)
            self._stats.active_workers = len(self._active_calls)
            logger.info(
                "Stats: launched=%d answered=%d failed=%d cps=%d active=%d queue=%d",
                self._stats.launched, self._stats.answered, self._stats.failed,
                self._stats.current_cps, len(self._active_calls),
                self._queue.qsize(),
            )
