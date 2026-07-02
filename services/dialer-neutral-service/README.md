# Neutral Dialer Service

This folder is a project-neutral dialer service baseline for CoopFuturo.

It was derived from the sanitized Hyperion dialer, but the active integration
surface is no longer tied to CEDCO/R02. New projects should integrate through
project/tenant configuration and the neutral internal endpoints.

## Active Neutral Surface

- `POST /internal/dialer/calls/dry-run`
  - Validates the single-call contract.
  - Requires consent and idempotency.
  - Never calls a provider.
  - Never dials a number.
- `POST /internal/dialer/calls/dispatch`
  - Present as the future live contract.
  - Deliberately blocked by default.
- `GET /internal/dialer/readiness`
  - Reports dry-run readiness, idempotency mode, provider-egress state and live-dispatch state.
- `GET /internal/dialer/whatsapp/readiness`
  - Reports WhatsApp notification gates without exposing tokens or phone numbers.
- `POST /internal/dialer/whatsapp/messages/dry-run`
  - Validates one WhatsApp text notification with consent and idempotency.
  - Never calls WhatsApp.
- `POST /internal/dialer/whatsapp/messages/send`
  - Future live notification contract.
  - Deliberately blocked unless WhatsApp egress and send flags plus runtime credentials are present.

The legacy `/internal/hyperion` route remains in this copy only for backwards
compatibility. Use `/internal/dialer` for CoopFuturo and any new project.

## Neutral Domain Boundary

Project-neutral inbound simulation lives in:

- `src/Dialer/core/domain/inbound_project.py`

It uses:

- `tenant_ref`
- `project_ref`
- generic voice-provider/gateway synthetic adapters
- human/queue handoff targets
- provider egress disabled by default
- live calls disabled by default
- WhatsApp provider egress disabled by default

It does not mention or require CEDCO/R02.

## CoopFuturo Example Config

Example project configuration:

- `config/projects/coop-futuro.example.json`

The config uses logical refs only. Do not paste provider IDs, real phone numbers,
API keys, secrets, transcript data or audio URLs into this repo.

## Safety Defaults

- Provider egress: disabled.
- Live dispatch: disabled.
- Transfer-to-number: disabled.
- WhatsApp send: disabled.
- Secret values: not stored in Git.
- Provider identifiers: use logical refs only.
- Raw transcripts/audio: not stored.

## Legacy Material

Some historical documents, scripts and tests from the source sanitized dialer
still mention Hyperion, ElevenLabs, CEDCO or R02. Treat them as reference
material only unless they are explicitly listed above as active neutral surface.

See:

- `docs/PROJECT_ADAPTER_CONTRACT.md`
- `docs/LEGACY_CEDCO_R02_REFERENCE.md`

## Local Verification

Targeted neutral checks:

```bash
python -m pytest src/Dialer/tests/unit/test_project_inbound_boundary.py src/Dialer/tests/adapters/primary/api/test_internal_dialer.py
```

Repository hygiene checks from the source dialer remain available:

```bash
python scripts/secret-scan.py
python scripts/prohibited-file-scan.py
python scripts/dangerous-pattern-scan.py
git diff --check
```
