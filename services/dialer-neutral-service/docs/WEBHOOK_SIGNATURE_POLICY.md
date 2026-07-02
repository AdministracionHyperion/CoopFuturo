# Webhook Signature Policy

Production policy:

- If runtime environment is `production` or `prod`,
  `ELEVENLABS_WEBHOOK_SECRET` is mandatory.
- Missing secret rejects the webhook.
- Missing or invalid signature rejects the webhook.
- Secret values are never printed.

Development/test policy:

- Missing secret may be accepted for local webhook tests.
- This is not valid for production.

Implementation:

- `require_webhook_secret_for_environment(config)`.
- `verify_webhook_signature_required(body, header, config)`.
- FastAPI webhook routes apply the policy before JSON parsing work.
- Covered endpoints: `POST /webhooks/call-completed` and
  `POST /webhooks/call-status`.
