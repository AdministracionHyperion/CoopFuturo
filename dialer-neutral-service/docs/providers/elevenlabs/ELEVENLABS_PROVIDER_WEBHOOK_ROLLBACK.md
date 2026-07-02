# ElevenLabs Provider Webhook Rollback

## Ownership

Rollback ownership is split into three controls:

- provider owner disables the real provider webhook or staging agent override;
- staging owner disables the public Traefik route;
- dialer owner disables webhook processing flags.

## Order

1. Disable provider webhook delivery for the staging agent.
2. Disable the public staging route.
3. Set dialer public/real provider webhook processing flags to disabled.
4. Keep provider egress and live dispatch disabled.
5. Run staging health checks.
6. Record sanitized evidence only.

## Safety Rules

- No calls are made during rollback.
- No transcript/audio/raw payload is accessed.
- No secrets are printed or committed.
- No production database migration is run from this repository.
- Any destructive action requires a separate approved incident loop.

## D02-AUTO-23 Status

Rollback was not executed because staging remained healthy. Rollback ownership and order are
documented for the next pilot-readiness gate.
