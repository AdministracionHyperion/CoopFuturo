# ElevenLabs Provider Readiness Gates

H10 adds executable readiness gates for the future ElevenLabs integration. The
gates are intentionally config-only and response-safe: they do not call
ElevenLabs, load secrets, read `.env`, connect to Secret Manager, deploy, or
touch a VM.

## Model

`ElevenLabsProviderReadiness` reports:

- `provider_name=elevenlabs`.
- `provider_mode`.
- `provider_egress_enabled`.
- `live_calls_enabled`.
- required ref presence booleans.
- `sandbox_ready`.
- `live_ready`.
- blockers.
- warnings.

The model exposes booleans and mode names only. It must not expose real ref
values, provider identifiers, phone numbers, webhook material, API keys, or SIP
credentials.

H11 extends the model with resolver boundary fields:

- refs declared booleans;
- `resolver_available`;
- `resolver_mode`;
- `required_refs_resolvable`;
- `secret_values_exposed=false`.

## Modes

| Mode | Current behavior |
| --- | --- |
| `disabled` | Default. Provider cannot be invoked. |
| `sandbox_candidate` | Can prove refs are present, but egress remains false. |
| `future_live` | Always blocked in this sanitized repo. |

## Effective Defaults

- `ELEVENLABS_PROVIDER_MODE=disabled`.
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED=false`.
- `ELEVENLABS_LIVE_CALLS_ENABLED=false`.
- `sandbox_ready=false` unless sandbox candidate refs are complete.
- `live_ready=false` always in this repo.

## Provider Gate

`ElevenLabsProviderGate` blocks before calling the underlying adapter when:

- provider mode is disabled;
- provider egress is false;
- live calls are false;
- required refs are missing;
- `live_ready` is false.

The gate also blocks catalog methods so a future client cannot use provider
egress through agent or phone-number listing paths while the repo remains in the
sanitized state.

H11 additionally blocks provider use when:

- the resolver is disabled;
- required refs are not resolvable;
- resolver output would expose values.

## Current Decision

Having an ElevenLabs account does not authorize egress. H10 is still no-go for
sandbox provider egress, live calls, production, VM changes, deploys, SIP real
traffic, Twilio real traffic, and real customer data.
