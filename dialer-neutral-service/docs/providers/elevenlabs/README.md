# ElevenLabs Secure Provider Inventory

This folder is a secure planning surface for a future ElevenLabs integration.
It does not configure ElevenLabs, enable provider egress, store secrets, or
approve live calling.

## Files

- `ELEVENLABS_SECURE_ACCOUNT_INVENTORY.md`: required data names only.
- `ELEVENLABS_SECRET_REFS.md`: future Secret Manager ref policy.
- `ELEVENLABS_WEBHOOK_SIGNATURE_CHECKLIST.md`: webhook signature gates.
- `ELEVENLABS_WEBHOOK_AUTH_REPLAY_IDEMPOTENCY.md`: synthetic webhook auth,
  replay, and idempotency model.
- `ELEVENLABS_WEBHOOK_SANITIZER_REHEARSAL.md`: synthetic webhook sanitizer
  rehearsal.
- `ELEVENLABS_PRIVATE_WEBHOOK_STAGING_ENDPOINT.md`: private staging-only
  synthetic webhook endpoint contract.
- `ELEVENLABS_PRIVATE_WEBHOOK_VM_VALIDATION.md`: VM loopback/internal
  validation of the private synthetic webhook endpoint.
- `ELEVENLABS_PROVIDER_WEBHOOK_CAPABILITY_MATRIX.md`: D02-AUTO-19 provider
  webhook capability review.
- `ELEVENLABS_REAL_PROVIDER_WEBHOOK_METADATA_ONLY_READINESS.md`: real provider
  metadata-only webhook readiness state and blockers.
- `ELEVENLABS_WEBHOOK_NEXT_GO_NO_GO.md`: current webhook go/no-go gates after
  provider capability discovery and D02-AUTO-22 provider connection.
- `ELEVENLABS_PUBLIC_WEBHOOK_THREAT_MODEL.md`: D02-AUTO-20 public staging
  webhook threat model.
- `ELEVENLABS_PUBLIC_WEBHOOK_STAGING_BLUEPRINT.md`: future public route
  blueprint, not applied.
- `ELEVENLABS_PUBLIC_WEBHOOK_STAGING_EXPOSURE.md`: D02-AUTO-21A public
  staging route exposure result, synthetic-only.
- `ELEVENLABS_TRAEFIK_PUBLIC_WEBHOOK_STAGING.md`: Traefik ingress model and
  rollback status for the public staging route.
- `ELEVENLABS_PUBLIC_WEBHOOK_SYNTHETIC_VALIDATION.md`: synthetic signed
  validation matrix for the public staging route.
- `ELEVENLABS_SANDBOX_VALIDATION_PLAN.md`: future sandbox validation plan.
- `ELEVENLABS_PROVIDER_EGRESS_APPROVAL.md`: approval checklist before egress.
- `ELEVENLABS_GO_NO_GO_CHECKLIST.md`: current go/no-go state.
- `ELEVENLABS_PROVIDER_READINESS_GATES.md`: H10 runtime/provider gates.
- `ELEVENLABS_CONFIG_POLICY.md`: H10 config validation policy.
- `ELEVENLABS_SECRET_REF_RESOLUTION.md`: H11 resolver boundary.
- `ELEVENLABS_SECRET_RESOLUTION_GO_NO_GO.md`: H11 go/no-go state.
- `ELEVENLABS_SYNTHETIC_RESOLUTION_REHEARSAL.md`: H12 synthetic rehearsal.
- `ELEVENLABS_ACCOUNT_MIGRATION_PLAN.md`: no-secrets account migration plan.
- `TELYACO_DDI_IMPORT_PLAN.md`: no-secrets Telyaco DDI/SIP import plan.
- `ELEVENLABS_AGENT_CREATION_CHECKLIST.md`: human inputs and safety gates for
  agent creation.
- `ELEVENLABS_PROVIDER_INPUTS_REQUIRED.md`: provider inputs that must be supplied
  outside Git and prompts.
- `ELEVENLABS_READONLY_INVENTORY_TOOL.md`: read-only no-secrets inventory tool.
- `ELEVENLABS_PROVIDER_INVENTORY_RUNBOOK.md`: inventory execution runbook.
- `ELEVENLABS_DDI_CANDIDATE_MAPPING.md`: private DDI candidate mapping rules.
- `ELEVENLABS_AGENT_SPEC_DRAFT.md`: no-mutation new-agent draft.

## Default Posture

- Provider mode is `disabled`.
- Provider egress is `false`.
- Live calls are `false`.
- Live calls are no-go.
- Production is no-go.
- Having an ElevenLabs account does not authorize provider egress.
- Secret values and real provider identifiers must not be pasted into Git,
  ChatGPT/Codex, issues, logs, docs, templates, CI configuration, or test data.

## Allowed Scope

The only allowed artifacts in this folder are inventory names, placeholder ref
names, future approval checklists, and non-operational validation criteria.
Actual ElevenLabs account values belong only in a future approved Secret Manager
workflow.

## H10 Readiness Gates

H10 adds a response-safe `ElevenLabsProviderReadiness` model, a config policy
for ref-only provider settings, and a provider gate wrapper that blocks calls
before any underlying adapter can be invoked. The runtime readiness response may
include `providers.elevenlabs`, but it exposes only booleans, mode names,
blockers, and warnings.

Current effective state:

- `ELEVENLABS_PROVIDER_MODE=disabled`.
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED=false`.
- `ELEVENLABS_LIVE_CALLS_ENABLED=false`.
- Sandbox candidate status can only prove ref completeness; it still does not
  enable egress.
- Future H13 approval work is required before any sandbox provider egress.

## H11 Secret Ref Boundary

H11 adds `SecretRef`, `SecretRefResolverPort`, `DisabledSecretRefResolver`,
`InMemoryTestSecretRefResolver`, `SecretResolutionResult`, and
`ProviderSecretRefs`. The default runtime resolver is disabled. Readiness can
report declared refs and resolver status, but it must never expose values.

There is still no Secret Manager adapter, no provider egress, and no live-call
approval. A future H13 or approved INFRA change is required before connecting a
real Secret Manager resolver.

## H12 Synthetic Resolution Rehearsal

H12 adds a test-only provider config resolution rehearsal. It uses declared
ElevenLabs/SIP refs and `TEST_ONLY` in-memory material to prove that resolution
status can be counted and redacted without exposing values. Provider egress and
live calls remain false, and a future H13 contract is still required before any
real Secret Manager adapter.

## H13 Secret Manager Contract

H13 defines a Secret Manager backend model, resolver contract, disabled default
resolver, future backend stubs, and readiness section. Future backends are not
implemented, `in_memory_test` remains test/rehearsal only, provider egress
remains false, live calls remain false, and the API key still never enters the
repo.
