# Dialer Sanitized Export Manifest

Fecha: 2026-06-27T07:42:49.077740+00:00

Origen:

- Stack: `/opt/ia-calls`
- Dialer API: `/opt/ia-calls/Dialer_Calls_Old_Verified-main/Dialer_Calls_Old_Verified-main/Dialer`
- Compose: `/opt/ia-calls/docker-compose.prod.yml`

Destino:

- `/tmp/hyperion-dialer-sanitized-export`

Restricciones:

- No contiene `.env` ni valores productivos.
- No contiene DB dumps, logs crudos, audios, transcripts, certificados ni llaves privadas.
- No se hizo `git init`, commit ni push.
- No se reiniciaron servicios.
- No se ejecutaron llamadas.

Carpetas:

- `src/`: codigo fuente sanitizado del Dialer API.
- `docs/`: documentacion de arquitectura, endpoints, flujos y recomendacion Hyperion.
- `config/`: compose sanitizado y `env.example` sin valores reales.
- `reports/`: reportes de auditoria y sanitizacion.
- `scripts/`: herramientas locales de validacion.

Secret scan: `SECRET_SCAN_PASSED`
Tarball: `/tmp/hyperion-dialer-sanitized-export.tar.gz`

## Tree

```text
- .gitignore
- DIALER_MANIFEST.md
- README.md
+ config
  - config/docker-compose.sanitized.yml
  - config/env.example
+ docs
  - docs/COMPOSE_SURFACE.md
  - docs/DIALER_ARCHITECTURE.md
  - docs/DIALER_CALL_FLOW.md
  - docs/DIALER_ELEVENLABS_SIP_FLOW.md
  - docs/DIALER_ENDPOINT_MAP.md
  - docs/DIALER_HARDENING_BACKLOG.md
  - docs/DIALER_HYPERION_INTEGRATION_RECOMMENDATION.md
  - docs/DIALER_SECRET_SURFACE.md
  - docs/DIALER_WEBHOOK_FLOW.md
  - docs/WEBAPP_SURFACE.md
+ reports
  - reports/DIALER_READONLY_AUDIT_REPORT.md
  - reports/DIALER_SANITIZATION_REPORT.md
+ scripts
  - scripts/secret-scan.py
+ src
  + src/Dialer
    - src/Dialer/.dockerignore
    - src/Dialer/.gitignore
    - src/Dialer/README.md
    + src/Dialer/adapters
      - src/Dialer/adapters/__init__.py
      + src/Dialer/adapters/primary
        - src/Dialer/adapters/primary/__init__.py
        + src/Dialer/adapters/primary/api
          - src/Dialer/adapters/primary/api/__init__.py
          - src/Dialer/adapters/primary/api/app.py
          + src/Dialer/adapters/primary/api/routes
            - src/Dialer/adapters/primary/api/routes/__init__.py
            - src/Dialer/adapters/primary/api/routes/agents.py
            - src/Dialer/adapters/primary/api/routes/analytics.py
            - src/Dialer/adapters/primary/api/routes/auth.py
            - src/Dialer/adapters/primary/api/routes/calls.py
            - src/Dialer/adapters/primary/api/routes/campaigns.py
            - src/Dialer/adapters/primary/api/routes/ddis.py
            - src/Dialer/adapters/primary/api/routes/demo.py
            - src/Dialer/adapters/primary/api/routes/scheduler.py
            - src/Dialer/adapters/primary/api/routes/webhooks.py
          + src/Dialer/adapters/primary/api/schemas
            - src/Dialer/adapters/primary/api/schemas/__init__.py
            - src/Dialer/adapters/primary/api/schemas/agent_schemas.py
            - src/Dialer/adapters/primary/api/schemas/analytics_schemas.py
            - src/Dialer/adapters/primary/api/schemas/auth_schemas.py
            - src/Dialer/adapters/primary/api/schemas/call_schemas.py
            - src/Dialer/adapters/primary/api/schemas/common.py
            - src/Dialer/adapters/primary/api/schemas/ddi_schemas.py
            - src/Dialer/adapters/primary/api/schemas/demo_schemas.py
            - src/Dialer/adapters/primary/api/schemas/scheduler_schemas.py
            - src/Dialer/adapters/primary/api/schemas/webhook_schemas.py
          - src/Dialer/adapters/primary/api/security.py
        + src/Dialer/adapters/primary/gui
          - src/Dialer/adapters/primary/gui/__init__.py
          - src/Dialer/adapters/primary/gui/app_controller.py
          - src/Dialer/adapters/primary/gui/main_window.py
          + src/Dialer/adapters/primary/gui/widgets
            - src/Dialer/adapters/primary/gui/widgets/__init__.py
      + src/Dialer/adapters/secondary
        - src/Dialer/adapters/secondary/__init__.py
        + src/Dialer/adapters/secondary/amd
          - src/Dialer/adapters/secondary/amd/__init__.py
          - src/Dialer/adapters/secondary/amd/amd_http_client.py
        + src/Dialer/adapters/secondary/asr
          - src/Dialer/adapters/secondary/asr/__init__.py
          - src/Dialer/adapters/secondary/asr/asr_feedback_publisher.py
          - src/Dialer/adapters/secondary/asr/asr_number_rotation.py
          - src/Dialer/adapters/secondary/asr/static_number_rotation.py
        + src/Dialer/adapters/secondary/elevenlabs
          - src/Dialer/adapters/secondary/elevenlabs/__init__.py
          - src/Dialer/adapters/secondary/elevenlabs/elevenlabs_agent_repo.py
          - src/Dialer/adapters/secondary/elevenlabs/elevenlabs_call_provider.py
          - src/Dialer/adapters/secondary/elevenlabs/elevenlabs_phone_repo.py
        + src/Dialer/adapters/secondary/gcs
          - src/Dialer/adapters/secondary/gcs/__init__.py
          - src/Dialer/adapters/secondary/gcs/gcs_audio_storage.py
          - src/Dialer/adapters/secondary/gcs/gcs_transcript_storage.py
        + src/Dialer/adapters/secondary/postgres
          - src/Dialer/adapters/secondary/postgres/__init__.py
          - src/Dialer/adapters/secondary/postgres/call_repository.py
          - src/Dialer/adapters/secondary/postgres/campaign_repository.py
          - src/Dialer/adapters/secondary/postgres/db_connection.py
          - src/Dialer/adapters/secondary/postgres/schema.sql
        + src/Dialer/adapters/secondary/redis
          - src/Dialer/adapters/secondary/redis/__init__.py
          - src/Dialer/adapters/secondary/redis/call_queue.py
          - src/Dialer/adapters/secondary/redis/metrics_bus.py
    - src/Dialer/container.py
    + src/Dialer/core
      - src/Dialer/core/__init__.py
      + src/Dialer/core/domain
        - src/Dialer/core/domain/__init__.py
        + src/Dialer/core/domain/entities
          - src/Dialer/core/domain/entities/__init__.py
          - src/Dialer/core/domain/entities/agent.py
          - src/Dialer/core/domain/entities/call.py
          - src/Dialer/core/domain/entities/campaign.py
          - src/Dialer/core/domain/entities/ddi.py
          - src/Dialer/core/domain/entities/schedule_slot.py
        + src/Dialer/core/domain/events
          - src/Dialer/core/domain/events/__init__.py
          - src/Dialer/core/domain/events/call_answered.py
          - src/Dialer/core/domain/events/call_classified.py
          - src/Dialer/core/domain/events/call_completed.py
          - src/Dialer/core/domain/events/call_failed.py
          - src/Dialer/core/domain/events/call_initiated.py
        + src/Dialer/core/domain/value_objects
          - src/Dialer/core/domain/value_objects/__init__.py
          - src/Dialer/core/domain/value_objects/call_status.py
          - src/Dialer/core/domain/value_objects/phone_number.py
          - src/Dialer/core/domain/value_objects/time_window.py
      + src/Dialer/core/ports
        - src/Dialer/core/ports/__init__.py
        + src/Dialer/core/ports/inbound
          - src/Dialer/core/ports/inbound/__init__.py
          - src/Dialer/core/ports/inbound/i_campaign_service.py
          - src/Dialer/core/ports/inbound/i_ml_optimizer.py
          - src/Dialer/core/ports/inbound/i_scheduler_service.py
        + src/Dialer/core/ports/outbound
          - src/Dialer/core/ports/outbound/__init__.py
          - src/Dialer/core/ports/outbound/i_audio_storage.py
          - src/Dialer/core/ports/outbound/i_call_provider.py
          - src/Dialer/core/ports/outbound/i_call_repository.py
          - src/Dialer/core/ports/outbound/i_feedback_publisher.py
          - src/Dialer/core/ports/outbound/i_machine_detector.py
          - src/Dialer/core/ports/outbound/i_metrics_bus.py
          - src/Dialer/core/ports/outbound/i_number_rotation.py
          - src/Dialer/core/ports/outbound/i_transcript_storage.py
      + src/Dialer/core/use_cases
        - src/Dialer/core/use_cases/__init__.py
        - src/Dialer/core/use_cases/import_contact_list.py
        - src/Dialer/core/use_cases/launch_campaign.py
        - src/Dialer/core/use_cases/optimize_schedule.py
        - src/Dialer/core/use_cases/record_call_outcome.py
        - src/Dialer/core/use_cases/rotate_ddi.py
        - src/Dialer/core/use_cases/schedule_calls.py
    + src/Dialer/docker
      - src/Dialer/docker/Dockerfile.dialer
      - src/Dialer/docker/Dockerfile.gui
      - src/Dialer/docker/Dockerfile.worker
      + src/Dialer/docker/grafana
        + src/Dialer/docker/grafana/dashboards
          - src/Dialer/docker/grafana/dashboards/dialer_dashboard.json
      - src/Dialer/docker/prometheus.yml
    - src/Dialer/docker-compose.prod.yml
    + src/Dialer/docs
      - src/Dialer/docs/README.md
      - src/Dialer/docs/openapi.json
    + src/Dialer/gui
      - src/Dialer/gui/__init__.py
      - src/Dialer/gui/app.py
    + src/Dialer/infrastructure
      - src/Dialer/infrastructure/__init__.py
      + src/Dialer/infrastructure/compliance
        - src/Dialer/infrastructure/compliance/__init__.py
        - src/Dialer/infrastructure/compliance/colombia_validator.py
        - src/Dialer/infrastructure/compliance/dnc_checker.py
        - src/Dialer/infrastructure/compliance/state_rules.py
        - src/Dialer/infrastructure/compliance/tcpa_validator.py
        - src/Dialer/infrastructure/compliance/timezone_resolver.py
      - src/Dialer/infrastructure/ddi_calculator.py
      + src/Dialer/infrastructure/engine
        - src/Dialer/infrastructure/engine/__init__.py
        - src/Dialer/infrastructure/engine/backpressure.py
        - src/Dialer/infrastructure/engine/call_dispatcher.py
        - src/Dialer/infrastructure/engine/circuit_breaker.py
        - src/Dialer/infrastructure/engine/dead_letter_queue.py
        - src/Dialer/infrastructure/engine/event_bus.py
        - src/Dialer/infrastructure/engine/rate_limiter.py
        - src/Dialer/infrastructure/engine/retry_manager.py
        - src/Dialer/infrastructure/engine/worker_pool.py
      + src/Dialer/infrastructure/ml
        - src/Dialer/infrastructure/ml/__init__.py
        - src/Dialer/infrastructure/ml/adaptive_cps.py
        - src/Dialer/infrastructure/ml/feature_engineering.py
        - src/Dialer/infrastructure/ml/model_trainer.py
        - src/Dialer/infrastructure/ml/predictor.py
        - src/Dialer/infrastructure/ml/scheduler_model.py
      + src/Dialer/infrastructure/monitoring
        - src/Dialer/infrastructure/monitoring/__init__.py
        - src/Dialer/infrastructure/monitoring/alert_manager.py
        - src/Dialer/infrastructure/monitoring/health_check.py
        - src/Dialer/infrastructure/monitoring/prometheus_metrics.py
    - src/Dialer/pyproject.toml
    - src/Dialer/requirements.txt
    + src/Dialer/tests
      - src/Dialer/tests/__init__.py
      + src/Dialer/tests/adapters
        + src/Dialer/tests/adapters/primary
          + src/Dialer/tests/adapters/primary/api
            - src/Dialer/tests/adapters/primary/api/test_auth.py
            - src/Dialer/tests/adapters/primary/api/test_campaigns_api.py
        + src/Dialer/tests/adapters/secondary
          - src/Dialer/tests/adapters/secondary/__init__.py
          + src/Dialer/tests/adapters/secondary/elevenlabs
            - src/Dialer/tests/adapters/secondary/elevenlabs/__init__.py
            - src/Dialer/tests/adapters/secondary/elevenlabs/test_call_provider_retry.py
      - src/Dialer/tests/conftest.py
      + src/Dialer/tests/integration
        - src/Dialer/tests/integration/__init__.py
        - src/Dialer/tests/integration/test_adapters.py
        - src/Dialer/tests/integration/test_call_repository_buffer_race.py
      + src/Dialer/tests/load
        - src/Dialer/tests/load/__init__.py
        - src/Dialer/tests/load/test_throughput.py
      + src/Dialer/tests/unit
        - src/Dialer/tests/unit/__init__.py
        - src/Dialer/tests/unit/test_amd_client.py
        - src/Dialer/tests/unit/test_api_swagger_metadata.py
        - src/Dialer/tests/unit/test_backpressure.py
        - src/Dialer/tests/unit/test_circuit_breaker.py
        - src/Dialer/tests/unit/test_colombia_compliance.py
        - src/Dialer/tests/unit/test_compliance.py
        - src/Dialer/tests/unit/test_entities.py
        - src/Dialer/tests/unit/test_event_bus.py
        - src/Dialer/tests/unit/test_ml_scheduler.py
        - src/Dialer/tests/unit/test_rate_limiter.py
        - src/Dialer/tests/unit/test_retry_manager.py
```
