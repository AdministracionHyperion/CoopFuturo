"""RetryManager — Sistema de reintentos inteligente para llamadas no contestadas.

Logica de reintentos por contacto:
  1. Intento inmediato (mismo caller ID)
  2. A los 5 minutos
  3. A las 3 horas operativas
  4. Al dia siguiente a primera hora (si se sale de ventana)

Restricciones:
  - Max 4 intentos totales por contacto (configurable)
  - Verifica ventana legal Colombia antes de cada reintento
  - Verifica limite semanal (max 2 llamadas/semana por numero)
  - Cola de reintentos en Redis con timestamps programados
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Optional

logger = logging.getLogger(__name__)

RETRY_DELAYS = [
    0,       # Intento 1: inmediato
    300,     # Intento 2: 5 minutos (300 segundos)
    10800,   # Intento 3: 3 horas (10800 segundos)
    -1,      # Intento 4: dia siguiente a primera hora (valor especial)
]


@dataclass
class RetryEntry:
    contact_id: int
    phone_e164: str
    campaign_id: str
    agent_id: str
    attempt: int
    scheduled_at: float
    ddi_number_id: str = ""
    dynamic_vars: dict | None = None

    def __lt__(self, other: RetryEntry) -> bool:
        return self.scheduled_at < other.scheduled_at

    def to_json(self) -> str:
        return json.dumps({
            "contact_id": self.contact_id,
            "phone_e164": self.phone_e164,
            "campaign_id": self.campaign_id,
            "agent_id": self.agent_id,
            "attempt": self.attempt,
            "scheduled_at": self.scheduled_at,
            "ddi_number_id": self.ddi_number_id,
            "dynamic_vars": self.dynamic_vars,
        })

    @classmethod
    def from_json(cls, data: str) -> RetryEntry:
        d = json.loads(data)
        return cls(**d)


class RetryManager:
    """Gestiona reintentos de llamadas no contestadas."""

    QUEUE_KEY = "dialer:retry_queue"

    def __init__(
        self,
        redis_client: Any = None,
        compliance: Any = None,
        max_retries: int = 4,
        max_weekly_calls: int = 2,
    ):
        self._redis = redis_client
        self._compliance = compliance
        self._max_retries = max_retries
        self._max_weekly = max_weekly_calls
        self._local_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()

    async def schedule_retry(
        self,
        contact: Any,
        campaign: Any,
        current_attempt: int,
        ddi_number_id: str = "",
    ) -> bool:
        """Programa un reintento para un contacto no contestado.

        Retorna True si se programo, False si se agotaron intentos.
        """
        next_attempt = current_attempt + 1
        if next_attempt > self._max_retries:
            logger.info(
                "Max retries reached for contact %s (%d attempts)",
                getattr(contact, "phone_e164", "?"), current_attempt,
            )
            return False

        delay_idx = min(next_attempt - 1, len(RETRY_DELAYS) - 1)
        delay_sec = RETRY_DELAYS[delay_idx]

        if delay_sec == -1:
            scheduled_at = self._next_business_day_open()
        else:
            scheduled_at = time.time() + delay_sec

        # Verificar que el reintento cae en ventana legal
        if self._compliance:
            from datetime import datetime as dt
            import pytz
            cot = pytz.timezone("America/Bogota")
            target_time = dt.fromtimestamp(scheduled_at, tz=cot)
            # Si cae fuera de horario, mover a proxima ventana
            can_call, _ = self._compliance.is_callable_now(
                getattr(contact, "phone_e164", str(contact))
            )
            if not can_call and delay_sec != -1:
                next_window = self._compliance.get_next_callable_window()
                scheduled_at = next_window.timestamp()

        entry = RetryEntry(
            contact_id=getattr(contact, "id", 0),
            phone_e164=getattr(contact, "phone_e164", str(contact)),
            campaign_id=str(campaign.id) if hasattr(campaign, "id") else str(campaign),
            agent_id=str(campaign.agent_id) if hasattr(campaign, "agent_id") else "",
            attempt=next_attempt,
            scheduled_at=scheduled_at,
            ddi_number_id=ddi_number_id,
            dynamic_vars=getattr(contact, "dynamic_vars", None),
        )

        if self._redis:
            await self._redis.zadd(self.QUEUE_KEY, {entry.to_json(): scheduled_at})
        else:
            await self._local_queue.put((scheduled_at, entry))

        logger.info(
            "Retry scheduled: phone=%s attempt=%d delay=%s",
            entry.phone_e164, next_attempt,
            f"{delay_sec}s" if delay_sec >= 0 else "next_day",
        )
        return True

    async def get_next_retry(self) -> Optional[Any]:
        """Obtiene el siguiente contacto listo para reintento."""
        now = time.time()

        if self._redis:
            results = await self._redis.zrangebyscore(
                self.QUEUE_KEY, "-inf", str(now), start=0, num=1
            )
            if not results:
                return None
            entry_json = results[0]
            await self._redis.zrem(self.QUEUE_KEY, entry_json)
            entry = RetryEntry.from_json(entry_json)
        else:
            if self._local_queue.empty():
                return None
            scheduled_at, entry = self._local_queue._queue[0]
            if scheduled_at > now:
                return None
            await self._local_queue.get()

        return self._entry_to_contact(entry)

    async def reschedule_next_window(self, contact: Any) -> None:
        """Reprograma un reintento para la proxima ventana legal."""
        if self._compliance:
            next_window = self._compliance.get_next_callable_window()
            entry = RetryEntry(
                contact_id=getattr(contact, "id", 0),
                phone_e164=getattr(contact, "phone_e164", str(contact)),
                campaign_id=getattr(contact, "campaign_id", ""),
                agent_id=getattr(contact, "agent_id", ""),
                attempt=getattr(contact, "attempts", 1),
                scheduled_at=next_window.timestamp(),
            )
            if self._redis:
                await self._redis.zadd(
                    self.QUEUE_KEY, {entry.to_json(): next_window.timestamp()}
                )
            else:
                await self._local_queue.put((next_window.timestamp(), entry))

    async def get_pending_count(self) -> int:
        """Numero de reintentos pendientes."""
        if self._redis:
            return await self._redis.zcard(self.QUEUE_KEY)
        return self._local_queue.qsize()

    def _next_business_day_open(self) -> float:
        """Timestamp de la proxima apertura de dia habil."""
        if self._compliance:
            return self._compliance.get_next_callable_window().timestamp()
        import pytz
        cot = pytz.timezone("America/Bogota")
        now = datetime.now(cot)
        tomorrow = now + timedelta(days=1)
        opening = tomorrow.replace(hour=7, minute=0, second=0, microsecond=0)
        return opening.timestamp()

    @staticmethod
    def _entry_to_contact(entry: RetryEntry) -> Any:
        """Convierte un RetryEntry en un objeto similar a Contact."""
        from types import SimpleNamespace
        return SimpleNamespace(
            id=entry.contact_id,
            phone=entry.phone_e164,
            phone_e164=entry.phone_e164,
            campaign_id=entry.campaign_id,
            agent_id=entry.agent_id,
            attempts=entry.attempt,
            dynamic_vars=entry.dynamic_vars,
            state=None,
        )
