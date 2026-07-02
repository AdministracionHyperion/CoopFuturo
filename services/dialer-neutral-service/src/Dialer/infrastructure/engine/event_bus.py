"""Event Bus asincrono — desacopla el dispatcher de sus suscriptores.

El dispatcher publica eventos (CallInitiated, CallCompleted, CallFailed).
Los suscriptores (repo, GCS, ML, metrics) reaccionan sin bloquear al publisher.
Un handler fallido NO rompe los demas handlers.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)


class CallEventBus:
    """Bus de eventos para llamadas. Fan-out asincrono."""

    def __init__(self) -> None:
        self._subscribers: dict[type, list[Callable]] = {}

    def subscribe(self, event_type: type, handler: Callable) -> None:
        """Registra un handler para un tipo de evento."""
        self._subscribers.setdefault(event_type, []).append(handler)

    def unsubscribe(self, event_type: type, handler: Callable) -> None:
        """Remueve un handler de un tipo de evento."""
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    async def publish(self, event: Any) -> list[Exception]:
        """Publica un evento a todos los suscriptores.

        Ejecuta todos los handlers en paralelo.
        Retorna lista de excepciones de handlers fallidos (vacia si todo OK).
        """
        handlers = self._subscribers.get(type(event), [])
        if not handlers:
            return []

        results = await asyncio.gather(
            *[self._safe_call(h, event) for h in handlers],
            return_exceptions=True,
        )

        errors = [r for r in results if isinstance(r, Exception)]
        for err in errors:
            logger.error("Event handler failed for %s: %s", type(event).__name__, err)
        return errors

    @staticmethod
    async def _safe_call(handler: Callable, event: Any) -> Any:
        """Ejecuta un handler de forma segura."""
        try:
            result = handler(event)
            if asyncio.iscoroutine(result):
                return await result
            return result
        except Exception as e:
            logger.exception("Handler %s failed: %s", handler.__name__, e)
            raise

    @property
    def subscriber_count(self) -> int:
        return sum(len(h) for h in self._subscribers.values())

    def clear(self) -> None:
        self._subscribers.clear()
