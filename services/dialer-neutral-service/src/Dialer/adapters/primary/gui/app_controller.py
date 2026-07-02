"""AppController — puente entre GUI (Qt thread) y motor async.

Gestiona la comunicacion entre la interfaz PyQt6 y el CallDispatcher
asincrono, usando un event loop en un thread separado.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from pathlib import Path
from typing import Any, Optional

from core.domain.entities.campaign import Campaign
from core.use_cases.import_contact_list import Contact, ImportContactListUseCase
from infrastructure.engine.worker_pool import DispatcherStats

logger = logging.getLogger(__name__)


class AppController:
    def __init__(self, config: dict[str, Any]):
        self._config = config
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._dispatcher: Any = None
        self._scheduler: Any = None
        self._stats = DispatcherStats()
        self._is_running = False
        self._contacts: list[Contact] = []
        self._campaign: Optional[Campaign] = None
        self._call_provider: Any = None
        self._agent_repo: Any = None
        self._phone_repo: Any = None
        self._db_pool: Any = None

    @property
    def is_running(self) -> bool:
        return self._is_running

    def get_stats(self) -> DispatcherStats:
        if self._dispatcher:
            return self._dispatcher.stats
        return self._stats

    def start_async_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def _run_coro(self, coro: Any) -> Any:
        if self._loop and self._loop.is_running():
            future = asyncio.run_coroutine_threadsafe(coro, self._loop)
            return future.result(timeout=30)
        return None

    async def _init_providers(self) -> None:
        import aiohttp
        from adapters.secondary.elevenlabs import (
            ElevenLabsAgentRepo,
            ElevenLabsCallProvider,
            ElevenLabsPhoneRepo,
        )

        api_key = self._config.get("ELEVENLABS_API_KEY", "")
        session = aiohttp.ClientSession()
        self._call_provider = ElevenLabsCallProvider(api_key, session)
        self._agent_repo = ElevenLabsAgentRepo(api_key, session)
        self._phone_repo = ElevenLabsPhoneRepo(api_key, session)

    def load_agents(self, combo: Any) -> None:
        """Carga agentes desde ElevenLabs y los muestra en el combo."""
        async def _load():
            if not self._agent_repo:
                await self._init_providers()
            return await self._agent_repo.list_agents(force_refresh=True)

        try:
            agents = self._run_coro(_load())
            if agents:
                combo.clear()
                for agent in agents:
                    combo.addItem(f"{agent.name} ({agent.agent_id})", agent.agent_id)
        except Exception as e:
            logger.error("Error cargando agentes: %s", e)

    def load_contacts_file(self, path: str) -> int:
        """Importa contactos desde archivo Excel/CSV."""
        use_case = ImportContactListUseCase()
        self._contacts = use_case.parse_file(path, "")
        return len(self._contacts)

    def load_from_db(self) -> None:
        """Carga contactos pendientes desde la base de datos."""
        async def _load():
            if not self._db_pool:
                await self._init_db()
            async with self._db_pool.acquire() as conn:
                rows = await conn.fetch(
                    """SELECT id, campaign_id, phone, phone_e164, first_name, last_name,
                       dynamic_vars, status FROM contacts
                       WHERE status = 'pending' ORDER BY id LIMIT 100000"""
                )
                return [
                    Contact(
                        id=r["id"], campaign_id=str(r.get("campaign_id") or ""),
                        phone=r["phone"], phone_e164=r["phone_e164"],
                        first_name=r.get("first_name", ""), last_name=r.get("last_name", ""),
                    )
                    for r in rows
                ]

        try:
            contacts = self._run_coro(_load())
            if contacts:
                self._contacts = contacts
                logger.info("Cargados %d contactos desde DB", len(contacts))
        except Exception as e:
            logger.error("Error cargando contactos de DB: %s", e)

    async def _init_db(self) -> None:
        import asyncpg
        self._db_pool = await asyncpg.create_pool(
            host=self._config.get("DB_HOST"),
            port=int(self._config.get("DB_PORT", 5432)),
            database=self._config.get("DB_NAME"),
            user=self._config.get("DB_USER"),
            password=self._config.get("DB_PASSWORD"),
            min_size=2, max_size=10,
        )

    def start_campaign(
        self, agent_id: str, use_ml: bool, manual_cps: Optional[int] = None
    ) -> None:
        """Inicia una campana creando el CallDispatcher y arrancando el loop."""
        self._is_running = True
        self._campaign = Campaign.create(
            name="GUI Campaign",
            agent_id=agent_id,
            target_calls=len(self._contacts),
        )

        async def _start():
            if not self._call_provider:
                await self._init_providers()
            if not self._db_pool:
                await self._init_db()

            from infrastructure.compliance.colombia_validator import ColombiaComplianceValidator
            from infrastructure.engine.call_dispatcher import CallDispatcher
            from infrastructure.engine.rate_limiter import TokenBucketRateLimiter
            from infrastructure.engine.circuit_breaker import CircuitBreaker
            from infrastructure.engine.backpressure import BackpressureController
            from infrastructure.ml.scheduler_model import MLScheduler
            from adapters.secondary.asr.asr_number_rotation import ASRNumberRotationAdapter
            from adapters.secondary.postgres.call_repository import CallRepository
            from adapters.secondary.postgres.campaign_repository import CampaignRepository
            import aiohttp

            asr_session = aiohttp.ClientSession()
            asr_url = self._config.get("ASR_API_URL", "http://localhost:5000")
            rotator = ASRNumberRotationAdapter(asr_url, asr_session)
            call_repo = CallRepository(self._db_pool)
            campaign_repo = CampaignRepository(self._db_pool)
            compliance = ColombiaComplianceValidator(call_repo)

            cps = manual_cps or int(self._config.get("DEFAULT_CPS", 35))
            scheduler = MLScheduler(Path(self._config.get("ML_MODEL_PATH", "./infrastructure/ml/models/scheduler_v1.pkl")), call_repo)
            if not use_ml:
                scheduler.set_cps_override(cps)

            self._scheduler = scheduler
            self._dispatcher = CallDispatcher(
                call_provider=self._call_provider,
                number_rotator=rotator,
                call_repo=call_repo,
                contact_repo=campaign_repo,
                rate_limiter=TokenBucketRateLimiter(rate=float(cps), burst=float(cps) * 2),
                circuit_breaker=CircuitBreaker(),
                backpressure=BackpressureController(),
                scheduler=scheduler,
                compliance=compliance,
            )

            async def contact_gen():
                for c in self._contacts:
                    yield c

            await self._dispatcher.run(self._campaign, contact_gen())

        logger.info(
            "Iniciando campana: agent=%s contacts=%d use_ml=%s cps=%s",
            agent_id, len(self._contacts), use_ml, manual_cps,
        )

        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(_start(), self._loop)

    def pause_campaign(self) -> None:
        if self._dispatcher:
            self._dispatcher.pause()

    def stop_campaign(self) -> None:
        self._is_running = False
        if self._dispatcher:
            self._dispatcher.stop()

    def show_add_ddi_dialog(self, parent: Any) -> None:
        """Muestra dialogo para agregar un numero SIP VoIPCentral."""
        from PyQt6.QtWidgets import QInputDialog

        phone, ok = QInputDialog.getText(parent, "Agregar DDI", "Numero E.164 (ej: [PHONE_REDACTED]):")
        if not ok or not phone:
            return
        label, ok = QInputDialog.getText(parent, "Agregar DDI", "Label (ej: VoIPCentral-001):")
        if not ok or not label:
            return

        async def _import():
            if not self._phone_repo:
                await self._init_providers()
            return await self._phone_repo.import_voipcentral_number(phone, label)

        try:
            result = self._run_coro(_import())
            logger.info("DDI importado: %s", result)
        except Exception as e:
            logger.error("Error importando DDI: %s", e)

    def sync_ddis(self, table: Any) -> None:
        """Sincroniza lista de DDIs desde ElevenLabs."""
        async def _sync():
            if not self._phone_repo:
                await self._init_providers()
            return await self._phone_repo.list_phone_numbers()

        try:
            numbers = self._run_coro(_sync())
            if numbers and table:
                nums = numbers if isinstance(numbers, list) else numbers.get("phone_numbers", [])
                table.setRowCount(len(nums))
                for i, num in enumerate(nums):
                    table.setItem(i, 0, _item(num.get("phone_number", "")))
                    table.setItem(i, 1, _item(num.get("label", "")))
                    table.setItem(i, 2, _item(num.get("provider", "")))
                    agent = num.get("assigned_agent", {})
                    table.setItem(i, 3, _item(agent.get("agent_name", "") if agent else ""))
                    table.setItem(i, 4, _item("0"))
                    table.setItem(i, 5, _item("0"))
                    table.setItem(i, 6, _item("active"))
        except Exception as e:
            logger.error("Error sincronizando DDIs: %s", e)

    def force_retrain(self) -> None:
        """Fuerza reentrenamiento del modelo ML."""
        if not self._scheduler:
            logger.warning("No hay scheduler inicializado")
            return

        async def _retrain():
            await self._scheduler.retrain()

        try:
            self._run_coro(_retrain())
            logger.info("Reentrenamiento ML completado")
        except Exception as e:
            logger.error("Error en reentrenamiento ML: %s", e)

    def refresh_analytics(self, table: Any) -> None:
        """Actualiza tabla de analytics con datos de la DB."""
        async def _refresh():
            if not self._db_pool:
                await self._init_db()
            async with self._db_pool.acquire() as conn:
                try:
                    await conn.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY campaign_stats")
                except Exception:
                    pass
                rows = await conn.fetch("SELECT * FROM campaign_stats ORDER BY last_call_at DESC NULLS LAST")
                return [dict(r) for r in rows]

        try:
            rows = self._run_coro(_refresh())
            if rows and table:
                table.setRowCount(len(rows))
                for i, r in enumerate(rows):
                    table.setItem(i, 0, _item(r.get("name", "")))
                    table.setItem(i, 1, _item(r.get("status", "")))
                    table.setItem(i, 2, _item(str(r.get("total_calls", 0))))
                    table.setItem(i, 3, _item(str(r.get("answered", 0))))
                    table.setItem(i, 4, _item(str(r.get("voicemail", 0))))
                    table.setItem(i, 5, _item(str(r.get("failed", 0))))
                    table.setItem(i, 6, _item(f"{r.get('contact_rate_pct', 0)}%"))
                    table.setItem(i, 7, _item(f"{r.get('avg_duration', 0)}s"))
        except Exception as e:
            logger.error("Error actualizando analytics: %s", e)

    def test_db_connection(self) -> bool:
        try:
            import asyncpg

            async def _test():
                conn = await asyncio.wait_for(
                    asyncpg.connect(
                        host=self._config.get("DB_HOST"),
                        port=int(self._config.get("DB_PORT", 5432)),
                        database=self._config.get("DB_NAME"),
                        user=self._config.get("DB_USER"),
                        password=self._config.get("DB_PASSWORD"),
                    ),
                    timeout=5,
                )
                await conn.close()
                return True

            return self._run_coro(_test()) or False
        except Exception:
            return False


def _item(text: str) -> Any:
    from PyQt6.QtWidgets import QTableWidgetItem
    return QTableWidgetItem(str(text))
