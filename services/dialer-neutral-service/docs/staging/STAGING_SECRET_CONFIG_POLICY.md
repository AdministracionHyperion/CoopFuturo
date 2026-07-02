# Staging Secret And Config Policy

Staging configuration must use references only. Do not commit values.

Allowed config names:

- `IDEMPOTENCY_STORE_MODE`
- `IDEMPOTENCY_MIGRATION_STATUS`
- `DIALER_INTERNAL_ENDPOINTS_MODE`
- `DIALER_LIVE_DISPATCH_ENABLED`
- `DIALER_PROVIDER_EGRESS_ENABLED`
- `DIALER_RUNTIME_ENV`
- `DIALER_DB_CONFIG_REF`
- `AUTH_JWT_SECRET_REF`
- `ELEVENLABS_WEBHOOK_SECRET_REF`

Policy:

- No values in the repository.
- Use a secret manager or equivalent secure config reference.
- Do not commit real `.env` files.
- CI uses no secrets for sanitized validation.
- Staging secrets are provisioned manually or securely in the future.
- Do not store database connection strings in docs or templates.
- Do not print secret values in logs or readiness responses.

Readiness responses may include status and blocker names, but must not echo
secret references or secret values.
