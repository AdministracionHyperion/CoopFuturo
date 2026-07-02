# GCP Secret Manager Synthetic Refs

H15 uses synthetic refs for rehearsal only. They are not GCP resource values,
not service account values, and not provider IDs.

## Ref Set

- `hyperion/staging/dialer/elevenlabs-api-key`
- `hyperion/staging/dialer/elevenlabs-webhook-secret`
- `hyperion/staging/dialer/elevenlabs-agent-ref`
- `hyperion/staging/dialer/elevenlabs-phone-number-ref`
- `hyperion/staging/dialer/sip-trunk-ref`

## Rules

- Values must be marked `TEST_ONLY`.
- Values must not look like API keys.
- Values must not look like provider IDs.
- Values must not look like phone resource IDs.
- Values must not be E.164 phone numbers.
- Values must not be DB URLs.
- Values must not be service account JSON.
- Values must not contain private key material.

## Storage

Synthetic values live only in rehearsal/test code. They must not appear in
readiness, logs, PR bodies, CI output, screenshots, templates, `.env` files or
runtime config.
