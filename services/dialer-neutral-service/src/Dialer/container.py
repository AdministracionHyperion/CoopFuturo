"""Composition root — dependency injection container.

Single place that knows how to build every adapter and use case the Dialer
needs. Both the FastAPI REST layer (``adapters/primary/api/app.py``) and
the PyQt GUI (``adapters/primary/gui/app_controller.py``) can use it.

Usage::

    container = Container(config)
    await container.init()          # spins up aiohttp session, DB pool, etc.
    use_case = container.record_call_outcome_use_case
    ...
    await container.shutdown()      # graceful cleanup

Everything is async because the network and DB resources are async.

Graceful degradation:
    Optional dependencies (GCS, AMD, ASR) are built best-effort — if their
    credentials or URLs are missing/invalid, the container logs a warning
    and the downstream use cases receive ``None`` (they fall back to the
    pre-integration behaviour).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import aiohttp

from core.domain.security.redaction import safe_provider_ref

logger = logging.getLogger(__name__)


class Container:
    """Dependency injection container for the Dialer."""

    def __init__(self, config: dict[str, Any]):
        self._config = config
        self._session: Optional[aiohttp.ClientSession] = None
        self._db_pool: Any = None

        # Adapters (built in ``init``)
        self._call_provider: Any = None
        self._number_rotator: Any = None
        self._feedback_publisher: Any = None
        self._call_repo: Any = None
        self._campaign_repo: Any = None
        self._audio_storage: Any = None
        self._transcript_storage: Any = None
        self._machine_detector: Any = None
        self._event_bus: Any = None
        self._agent_repo: Any = None
        self._phone_repo: Any = None
        self._scheduler: Any = None
        self._whatsapp_notifier: Any = None
        self._whatsapp_readiness_cache: Any = None

        # Use cases
        self._record_call_outcome_use_case: Any = None

        self._initialised = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def init(self) -> None:
        if self._initialised:
            return

        self._session = aiohttp.ClientSession()
        await self._build_db_pool()
        await self._build_adapters()
        self._build_use_cases()

        self._initialised = True
        logger.info("Container initialised (AMD=%s, DB=%s)",
                    "on" if self._machine_detector else "off",
                    "on" if self._db_pool else "off")

    async def shutdown(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
        if self._db_pool and hasattr(self._db_pool, "close"):
            await self._db_pool.close()
        self._initialised = False

    # ------------------------------------------------------------------
    # Public getters (read-only)
    # ------------------------------------------------------------------

    @property
    def config(self) -> dict[str, Any]:
        return self._config

    @property
    def session(self) -> aiohttp.ClientSession:
        assert self._session is not None, "Container not initialised"
        return self._session

    @property
    def db_pool(self) -> Any:
        return self._db_pool

    @property
    def call_provider(self) -> Any:
        return self._call_provider

    @property
    def number_rotator(self) -> Any:
        return self._number_rotator

    @property
    def feedback_publisher(self) -> Any:
        return self._feedback_publisher

    @property
    def call_repo(self) -> Any:
        return self._call_repo

    @property
    def campaign_repo(self) -> Any:
        return self._campaign_repo

    @property
    def audio_storage(self) -> Any:
        return self._audio_storage

    @property
    def transcript_storage(self) -> Any:
        return self._transcript_storage

    @property
    def machine_detector(self) -> Any:
        return self._machine_detector

    @property
    def event_bus(self) -> Any:
        return self._event_bus

    @property
    def agent_repo(self) -> Any:
        return self._agent_repo

    @property
    def phone_repo(self) -> Any:
        return self._phone_repo

    @property
    def scheduler(self) -> Any:
        return self._scheduler

    @property
    def whatsapp_notifier(self) -> Any:
        return self._whatsapp_notifier

    @property
    def whatsapp_readiness(self) -> Any:
        return self._whatsapp_readiness()

    @property
    def record_call_outcome_use_case(self) -> Any:
        return self._record_call_outcome_use_case

    # ------------------------------------------------------------------
    # Factories (called on demand, e.g. when a campaign starts)
    # ------------------------------------------------------------------

    def can_build_dispatcher(self) -> tuple[bool, list[str]]:
        """Report whether ``build_dispatcher()`` would succeed.

        Returns ``(True, [])`` when every mandatory adapter is wired, or
        ``(False, [missing1, missing2, ...])`` otherwise so the API can
        surface a helpful 503 message instead of a raw ``TypeError``.
        """
        missing: list[str] = []
        if not self._call_provider:
            missing.append("call_provider (ElevenLabs provider readiness gates)")
        if not self._number_rotator:
            missing.append("number_rotator (ASR_API_URL)")
        if not self._call_repo:
            missing.append("call_repo (DB_*)")
        if not self._campaign_repo:
            missing.append("campaign_repo/contact_claim_repo (DB_*)")
        if not self._scheduler:
            missing.append("scheduler (requires call_repo)")
        return (not missing, missing)

    def build_dispatcher(self, *, cps: int | None = None) -> Any:
        """Construct a fresh ``CallDispatcher`` wired with the live adapters.

        A new dispatcher is returned on every call — the caller (usually the
        ``/campaigns/{id}/start`` endpoint) owns its lifecycle and is
        expected to keep a reference until the campaign finishes or is
        cancelled.

        Raises ``RuntimeError`` if any mandatory adapter is missing; the
        caller should convert that into an HTTP 503.
        """
        ok, missing = self.can_build_dispatcher()
        if not ok:
            raise RuntimeError(
                "Cannot build dispatcher — missing dependencies: "
                + ", ".join(missing)
            )

        from infrastructure.compliance.colombia_validator import (
            ColombiaComplianceValidator,
        )
        from infrastructure.engine.backpressure import BackpressureController
        from infrastructure.engine.call_dispatcher import CallDispatcher
        from infrastructure.engine.circuit_breaker import CircuitBreaker
        from infrastructure.engine.rate_limiter import TokenBucketRateLimiter

        effective_cps = int(cps or self._config.get("DEFAULT_CPS", 35))
        # ``COMPLIANCE_BYPASS=true`` in .env disables the Ley 2300
        # schedule checks so developers can smoke-test at 2am. In
        # production we require a SECOND explicit acknowledgement
        # (``COMPLIANCE_BYPASS_ACK=true``) to avoid someone flipping the
        # flag by accident; without the ACK the app refuses to start.
        # A CRITICAL banner is logged on every dispatcher build so the
        # bypass can never be forgotten silently.
        bypass = str(self._config.get("COMPLIANCE_BYPASS", "false")).lower() == "true"
        bypass_ack = str(self._config.get("COMPLIANCE_BYPASS_ACK", "false")).lower() == "true"
        app_env = str(self._config.get("APP_ENV", "development")).lower()
        if bypass and app_env in ("production", "prod") and not bypass_ack:
            raise RuntimeError(
                "COMPLIANCE_BYPASS=true in production requires explicit "
                "COMPLIANCE_BYPASS_ACK=true (Ley 2300 opt-out). Refusing to start."
            )
        if bypass and app_env in ("production", "prod"):
            logger.critical(
                "!!!! COMPLIANCE_BYPASS=ON in PRODUCTION — Ley 2300 disabled. "
                "Every out-of-window call is a SIC fine risk. Turn this OFF ASAP."
            )
        elif bypass:
            logger.warning(
                "COMPLIANCE_BYPASS is ON \u2014 Ley 2300 schedule checks skipped. "
                "Never ship like this to production."
            )
        compliance = ColombiaComplianceValidator(self._call_repo, bypass=bypass)

        return CallDispatcher(
            call_provider=self._call_provider,
            number_rotator=self._number_rotator,
            call_repo=self._call_repo,
            contact_repo=self._campaign_repo,
            rate_limiter=TokenBucketRateLimiter(
                rate=float(effective_cps),
                burst=float(max(effective_cps * 2, 2)),
            ),
            circuit_breaker=CircuitBreaker(),
            backpressure=BackpressureController(),
            scheduler=self._scheduler,
            compliance=compliance,
        )

    # ------------------------------------------------------------------
    # Builders
    # ------------------------------------------------------------------

    async def _build_db_pool(self) -> None:
        try:
            import asyncpg

            self._db_pool = await asyncpg.create_pool(
                host=self._config.get("DB_HOST"),
                port=int(self._config.get("DB_PORT", 5432)),
                database=self._config.get("DB_NAME"),
                user=self._config.get("DB_USER"),
                password=self._config.get("DB_PASSWORD"),
                min_size=2,
                max_size=10,
            )
        except Exception as e:  # noqa: BLE001 — defensive init
            logger.warning("DB pool not available: %s", e)
            self._db_pool = None

    async def _build_adapters(self) -> None:
        self._call_provider = self._try_build_elevenlabs()
        self._agent_repo = self._try_build_agent_repo()
        self._phone_repo = self._try_build_phone_repo()
        self._number_rotator = self._try_build_asr_rotator()
        self._feedback_publisher = self._try_build_feedback_publisher()
        self._call_repo = self._try_build_call_repo()
        self._campaign_repo = self._try_build_campaign_repo()
        self._audio_storage = self._try_build_audio_storage()
        self._transcript_storage = self._try_build_transcript_storage()
        self._machine_detector = self._try_build_machine_detector()
        self._scheduler = self._try_build_scheduler()
        self._whatsapp_notifier = self._try_build_whatsapp_notifier()

    def _try_build_elevenlabs(self) -> Any:
        try:
            from adapters.secondary.elevenlabs import (
                ElevenLabsCallProvider,
                ElevenLabsProviderGate,
            )
            readiness = self._elevenlabs_readiness()
            if not readiness.live_ready:
                logger.warning(
                    "ElevenLabs call provider disabled by readiness gates: %s",
                    readiness.blockers,
                )
                return None
            api_key = self._config.get("ELEVENLABS_API_KEY", "")
            if not api_key:
                logger.warning("ELEVENLABS_API_KEY not set — call provider disabled")
                return None
            provider = ElevenLabsCallProvider(api_key, self._session)
            return ElevenLabsProviderGate(provider, readiness)
        except Exception as e:  # noqa: BLE001
            logger.warning("ElevenLabs adapter init failed: %s", e)
            return None

    def _try_build_agent_repo(self) -> Any:
        try:
            from adapters.secondary.elevenlabs import ElevenLabsAgentRepo
            readiness = self._elevenlabs_readiness()
            if not readiness.provider_egress_enabled:
                logger.warning(
                    "ElevenLabs agent repo disabled by readiness gates: %s",
                    readiness.blockers,
                )
                return None
            api_key = self._config.get("ELEVENLABS_API_KEY", "")
            if not api_key:
                return None
            return ElevenLabsAgentRepo(api_key, self._session)
        except Exception as e:  # noqa: BLE001
            logger.warning("ElevenLabsAgentRepo init failed: %s", e)
            return None

    def _try_build_phone_repo(self) -> Any:
        try:
            from adapters.secondary.elevenlabs import ElevenLabsPhoneRepo
            readiness = self._elevenlabs_readiness()
            if not readiness.provider_egress_enabled:
                logger.warning(
                    "ElevenLabs phone repo disabled by readiness gates: %s",
                    readiness.blockers,
                )
                return None
            api_key = self._config.get("ELEVENLABS_API_KEY", "")
            if not api_key:
                return None
            return ElevenLabsPhoneRepo(api_key, self._session)
        except Exception as e:  # noqa: BLE001
            logger.warning("ElevenLabsPhoneRepo init failed: %s", e)
            return None

    def _try_build_scheduler(self) -> Any:
        if not self._call_repo:
            # Scheduler needs the repo to retrieve the last 24h of outcomes.
            return None
        try:
            from pathlib import Path
            from infrastructure.ml.scheduler_model import MLScheduler

            model_path = Path(
                self._config.get(
                    "ML_MODEL_PATH",
                    "./infrastructure/ml/models/scheduler_v1.pkl",
                )
            )
            return MLScheduler(model_path, self._call_repo)
        except Exception as e:  # noqa: BLE001
            logger.warning("MLScheduler init failed: %s", e)
            return None

    def _try_build_asr_rotator(self) -> Any:
        # Two rotators are available:
        #   * ASR (real one, Thompson Sampling + geo-matching) — requires
        #     the ASR microservice reachable at ASR_API_URL.
        #   * Static (fallback) — always returns a single configured DDI.
        #     Useful for demo / single-DDI deployments that don't want to
        #     stand up the full ASR stack.
        # Selection:
        #   * NUMBER_ROTATION_MODE=static  -> static
        #   * ASR_API_URL empty            -> static (degrade gracefully)
        #   * otherwise                    -> ASR adapter
        mode = str(self._config.get("NUMBER_ROTATION_MODE", "")).lower()
        asr_url = self._config.get("ASR_API_URL", "") or ""
        if mode == "static" or not asr_url.strip():
            try:
                from adapters.secondary.asr.static_number_rotation import (
                    StaticNumberRotationAdapter,
                )
                ddi_id = self._config.get("FALLBACK_DDI_PHONE_NUMBER_ID", "")
                ddi_num = self._config.get("FALLBACK_DDI_PHONE_NUMBER", "")
                if not ddi_id:
                    logger.warning(
                        "Static number rotation requested but "
                        "FALLBACK_DDI_PHONE_NUMBER_ID is empty — no rotator."
                    )
                    return None
                logger.info(
                    "Using StaticNumberRotationAdapter (phone_number_ref=%s)",
                    safe_provider_ref(ddi_id),
                )
                return StaticNumberRotationAdapter(
                    phone_number_id=ddi_id,
                    phone_number=ddi_num,
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("Static rotator init failed: %s", e)
                return None

        try:
            from adapters.secondary.asr.asr_number_rotation import (
                ASRNumberRotationAdapter,
            )
            timeout_ms = int(self._config.get("ASR_TIMEOUT_MS", 500))
            max_retries = int(self._config.get("ASR_MAX_RETRIES", 3))
            return ASRNumberRotationAdapter(
                asr_url=asr_url,
                session=self._session,
                timeout_ms=timeout_ms,
                max_retries=max_retries,
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("ASR adapter init failed: %s", e)
            return None

    def _try_build_feedback_publisher(self) -> Any:
        """Build the outbound publisher that reports call outcomes to the
        rotator. Reuses the same aiohttp session as every other adapter --
        only one TCP pool is needed per process.
        """
        try:
            from adapters.secondary.asr.asr_feedback_publisher import (
                ASRFeedbackPublisher,
            )
            asr_url = self._config.get("ASR_API_URL", "http://localhost:5000")
            # The feedback path is usually less contentious than the
            # rotator one (it's a fire-and-forget write), so we give it
            # a slightly generous timeout by default.
            timeout_ms = int(self._config.get("ASR_TIMEOUT_MS", 2000))
            return ASRFeedbackPublisher(
                asr_url=asr_url,
                session=self._session,
                timeout_ms=timeout_ms,
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("ASR feedback publisher init failed: %s", e)
            return None

    def _try_build_call_repo(self) -> Any:
        if not self._db_pool:
            return None
        try:
            from adapters.secondary.postgres import CallRepository
            return CallRepository(self._db_pool)
        except Exception as e:  # noqa: BLE001
            logger.warning("CallRepository init failed: %s", e)
            return None

    def _try_build_campaign_repo(self) -> Any:
        if not self._db_pool:
            return None
        try:
            from adapters.secondary.postgres import CampaignRepository
            return CampaignRepository(self._db_pool)
        except Exception as e:  # noqa: BLE001
            logger.warning("CampaignRepository init failed: %s", e)
            return None

    def _try_build_audio_storage(self) -> Any:
        try:
            from adapters.secondary.gcs import GCSAudioStorage
            creds = self._gcp_credentials()
            if not creds:
                return None
            return GCSAudioStorage(
                credentials_dict=creds,
                bucket_name=self._config.get("GCS_BUCKET_NAME", ""),
                project_id=self._config.get("GCS_PROJECT_ID", ""),
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("GCS audio storage init failed: %s", e)
            return None

    def _try_build_transcript_storage(self) -> Any:
        try:
            from adapters.secondary.gcs import GCSTranscriptStorage
            creds = self._gcp_credentials()
            if not creds:
                return None
            return GCSTranscriptStorage(
                credentials_dict=creds,
                bucket_name=self._config.get("GCS_BUCKET_NAME", ""),
                project_id=self._config.get("GCS_PROJECT_ID", ""),
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("GCS transcript storage init failed: %s", e)
            return None

    def _try_build_machine_detector(self) -> Any:
        """Build the AMD HTTP client when enabled.

        Returns None when ``AMD_ENABLED`` is falsy, so the record-call-outcome
        use case falls back to the pre-integration heuristic automatically.
        """
        enabled_raw = str(self._config.get("AMD_ENABLED", "true")).lower()
        if enabled_raw in ("false", "0", "no", "off"):
            logger.info("AMD disabled via AMD_ENABLED=%s", enabled_raw)
            return None
        try:
            from adapters.secondary.amd import AMDHttpClient
            amd_url = self._config.get("AMD_URL", "http://localhost:8000")
            timeout_ms = int(self._config.get("AMD_TIMEOUT_MS", 2500))
            max_retries = int(self._config.get("AMD_MAX_RETRIES", 2))
            max_audio_bytes = int(self._config.get("AMD_MAX_AUDIO_BYTES", 5 * 1024 * 1024))
            return AMDHttpClient(
                amd_url=amd_url,
                session=self._session,
                timeout_ms=timeout_ms,
                max_retries=max_retries,
                max_audio_bytes=max_audio_bytes,
                enabled=True,
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("AMD client init failed: %s — AMD disabled", e)
            return None

    def _try_build_whatsapp_notifier(self) -> Any:
        try:
            from adapters.secondary.whatsapp import (
                WhatsAppCloudNotifier,
                WhatsAppProviderGate,
            )
            from core.domain.providers.whatsapp_readiness import (
                read_whatsapp_access_token,
            )

            readiness = self._whatsapp_readiness()
            if not readiness.live_ready:
                logger.warning(
                    "WhatsApp notifier disabled by readiness gates: %s",
                    readiness.blockers,
                )
                return None
            access_token = read_whatsapp_access_token(self._config)
            if not access_token:
                logger.warning("WhatsApp access token not available - notifier disabled")
                return None
            notifier = WhatsAppCloudNotifier(
                access_token=access_token,
                phone_number_id=self._config.get("WHATSAPP_PHONE_NUMBER_ID", ""),
                graph_api_url=self._config.get("WHATSAPP_GRAPH_API_URL", ""),
                session=self._session,
                timeout_seconds=int(self._config.get("WHATSAPP_TIMEOUT_SECONDS", 30)),
            )
            return WhatsAppProviderGate(notifier, readiness)
        except Exception as e:  # noqa: BLE001
            logger.warning("WhatsApp notifier init failed: %s", e)
            return None

    def _elevenlabs_readiness(self) -> Any:
        from core.domain.providers.elevenlabs_readiness import (
            build_elevenlabs_provider_readiness,
        )

        return build_elevenlabs_provider_readiness(self._config)

    def _whatsapp_readiness(self) -> Any:
        if self._whatsapp_readiness_cache is None:
            from core.domain.providers.whatsapp_readiness import (
                build_whatsapp_provider_readiness,
            )

            self._whatsapp_readiness_cache = build_whatsapp_provider_readiness(
                self._config
            )
        return self._whatsapp_readiness_cache

    def _build_use_cases(self) -> None:
        # ``call_repo`` is the only hard requirement: without it the use
        # case cannot even look up the Call row. Everything else
        # (storages, AMD, feedback) is optional and the use case guards
        # each branch internally. This is what lets local dev work
        # without GCS credentials or the rotator.
        if not self._call_repo:
            logger.info("RecordCallOutcomeUseCase not wired (call_repo missing)")
            return

        from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

        max_audio_seconds = int(self._config.get("AMD_MAX_AUDIO_SECONDS", 3))

        self._record_call_outcome_use_case = RecordCallOutcomeUseCase(
            call_repo=self._call_repo,
            audio_storage=self._audio_storage,
            transcript_storage=self._transcript_storage,
            ml_feature_recorder=None,  # wired later when MLScheduler is running
            machine_detector=self._machine_detector,
            event_bus=self._event_bus,
            amd_max_audio_seconds=max_audio_seconds,
            feedback_publisher=self._feedback_publisher,
        )
        logger.info(
            "RecordCallOutcomeUseCase ready (amd=%s audio=%s transcript=%s feedback=%s)",
            "on" if self._machine_detector else "off",
            "on" if self._audio_storage else "off",
            "on" if self._transcript_storage else "off",
            "on" if self._feedback_publisher else "off",
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _gcp_credentials(self) -> Optional[dict]:
        """Build a service-account dict from flat env vars.

        Returns None when credentials are missing so GCS adapters skip init.
        """
        private_key_id = self._config.get("GOOGLE_CLOUD_PRIVATE_KEY_ID")
        client_email = self._config.get("GOOGLE_CLOUD_CLIENT_EMAIL")
        client_id = self._config.get("GOOGLE_CLOUD_CLIENT_ID")
        private_key = self._config.get("GOOGLE_CLOUD_PRIVATE_KEY")

        if not (private_key_id and client_email and private_key):
            return None

        return {
            "type": "service_account",
            "project_id": self._config.get("GCS_PROJECT_ID", ""),
            "private_key_id": private_key_id,
            "private_key": private_key.replace("\\n", "\n"),
            "client_email": client_email,
            "client_id": client_id or "",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
