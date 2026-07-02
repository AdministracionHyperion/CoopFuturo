# Staging Sandbox Deployment Plan

## Objective

Prepare a future controlled staging or sandbox deployment path for the sanitized
Dialer API. This plan is for dry-run validation only. It is not a production
deployment plan.

## Scope

Allowed scope:

- local developer validation;
- CI validation;
- future staging sandbox validation;
- internal Hyperion readiness checks;
- internal dry-run calls with synthetic payloads.

Out of scope:

- production rollout;
- production VM access;
- live outbound calls;
- provider egress;
- ElevenLabs live integration;
- SIP live integration;
- production database access;
- production customer data.

## Allowed Environments

- Local: developer workstation with sanitized repository only.
- CI: GitHub Actions `CI / Dialer Sanitized`.
- Future staging sandbox: controlled environment after operational approval.

## Components

- Dialer API.
- Staging Postgres, only after approved migration readiness.
- Staging Redis if required by a future runtime design.
- `GET /internal/hyperion/readiness`.
- `POST /internal/hyperion/calls/dry-run`.
- Sanitized templates under `config/staging-templates`.

## Prohibited Components

- Provider live call path.
- ElevenLabs live calls.
- SIP live calls.
- Real DDI.
- Production database.
- Real customer data.
- Raw logs, audio files or transcripts.

## Required Before Any Staging Deploy

- CI is green.
- Secret scan is green.
- Prohibited file scan is green.
- Dangerous pattern scan is green.
- Idempotency migration is reviewed.
- Secrets are provided only by secure references.
- Rollback plan is approved.
- Operational approval is recorded.
- Live dispatch remains disabled.
- Provider egress remains disabled.

## Deployment Shape

The first staging candidate must run dry-run-only. It may validate readiness and
synthetic dry-run behavior. It must not enable provider egress or live dispatch.
