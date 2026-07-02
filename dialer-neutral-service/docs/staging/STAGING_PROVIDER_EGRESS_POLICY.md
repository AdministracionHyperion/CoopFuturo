# Staging Provider Egress Policy

Provider egress remains disabled for H7.

Current policy:

- `provider_egress_enabled=false`.
- Live dispatch remains disabled.
- No ElevenLabs call is allowed.
- No SIP call is allowed.
- No DDI is used.
- No real outbound call is allowed.
- Dry-run validation is the only allowed staging candidate behavior.

Future provider egress enablement requires a separate H8 or H9 approval path,
including:

- sandbox provider configuration;
- explicit go/no-go decision;
- rollback owner;
- monitoring owner;
- security approval;
- operations approval;
- updated runbook;
- successful staging dry-run evidence.

This sanitized repo must not enable provider egress.
