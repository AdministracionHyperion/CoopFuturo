# ElevenLabs Secret Refs

This document defines future ref names and handling rules. It does not create
or store any secret.

## Required Refs

| Ref | Future content | Suggested naming pattern | Owner |
| --- | --- | --- | --- |
| `ELEVENLABS_API_KEY_REF` | Secret Manager ref for provider API key | `<secret-manager-project>/<env>/dialer/elevenlabs/api-key` | Security |
| `ELEVENLABS_AGENT_REF` | Secret Manager ref for provider agent identifier | `<secret-manager-project>/<env>/dialer/elevenlabs/agent-ref` | Voice integration lead |
| `ELEVENLABS_PHONE_NUMBER_REF` | Secret Manager ref for provider phone resource | `<secret-manager-project>/<env>/dialer/elevenlabs/phone-number-ref` | Voice integration lead |
| `ELEVENLABS_WEBHOOK_SECRET_REF` | Secret Manager ref for webhook signature secret | `<secret-manager-project>/<env>/dialer/elevenlabs/webhook-secret` | Security |
| `ELEVENLABS_WORKSPACE_REF` | Secret Manager ref for workspace metadata | `<secret-manager-project>/<env>/dialer/elevenlabs/workspace-ref` | Operations |
| `SIP_TRUNK_REF` | Secret Manager ref for approved sandbox SIP trunk metadata | `<secret-manager-project>/<env>/dialer/sip/trunk-ref` | Operations |
| `SIP_PROVIDER_CONFIG_REF` | Secret Manager ref for approved sandbox SIP provider config | `<secret-manager-project>/<env>/dialer/sip/provider-config-ref` | Operations |

## Runtime Gate Names

- `ELEVENLABS_PROVIDER_MODE` defaults to `disabled`.
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED` defaults to `false`.
- `ELEVENLABS_LIVE_CALLS_ENABLED` defaults to `false`.
- These are gates, not secret refs.
- Refs can make a future sandbox candidate complete, but they do not authorize
  egress by themselves.

## H11 Resolver Boundary

- Secret refs are parsed as `SecretRef` objects.
- `DisabledSecretRefResolver` is the default runtime resolver.
- `InMemoryTestSecretRefResolver` is test-only and uses synthetic non-secret
  values.
- No real Secret Manager resolver exists in H11.
- Resolver output must not expose values in readiness, logs, docs, tests, or
  PR bodies.
- Future Secret Manager resolution requires H13 or explicit INFRA approval.

## Where Refs And Values Must Not Go

- No secret values in Git.
- No secret values in ChatGPT/Codex.
- No secret values in tickets, issue comments, PR bodies, screenshots, logs, or
  local shell history.
- No real values in `.env` files committed to the repo.
- No real provider IDs in docs, tests, or templates.
- No real customer data in sandbox validation artifacts.

## Naming Rules

- Use environment-scoped Secret Manager refs.
- Do not encode raw secret values inside ref names.
- Do not encode real phone numbers or customer names inside ref names.
- Keep provider refs separate from SIP refs.
- Keep staging and production refs separate.
- Do not use real provider identifiers as ref names.

## Rotation Rules

Future rotation is required before any production approval and after any
suspected exposure, owner change, vendor account change, or provider webhook
configuration change.

Rotation evidence must include:

- rotation ticket or change record;
- owner approval;
- consumer restart or config reload evidence;
- post-rotation webhook signature validation evidence;
- confirmation that old versions are disabled according to policy.

## Ownership

- Security owns secret classification, storage policy, review gates, and
  signature requirements.
- Operations owns Secret Manager record creation, rotation execution, access
  review, rollback readiness, and monitoring.
- Engineering owns runtime consumption of refs, default disabled mode, egress
  gates, and test coverage.
- Product owns go/no-go acceptance for future sandbox and live-call milestones.
