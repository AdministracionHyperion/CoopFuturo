# PII-safe Logging

Helper module: `core.domain.security.redaction`.

Functions:

- `redact_sensitive(value)`.
- `sanitize_log_metadata(dict)`.
- `hash_phone(phone)`.
- `safe_provider_ref(ref)`.

Redaction coverage:

- Phone-like fields are hashed.
- Email, token, API key, secret, password and transcript/audio fields are redacted.
- Provider ids are converted to stable hashed references unless already safe aliases.

Updated call sites:

- Demo provider error audit/log path.
- Dispatcher compliance, DNC, weekly-limit and dispatch-error logs.
- Postgres compliance/weekly-count failure logs.
- DDI import error log.
- Static DDI selection startup log.
