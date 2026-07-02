# Staging Observability Checklist

Future staging dry-run validation should capture operational signals without
storing sensitive content.

- Logs are PII-safe.
- Correlation IDs are present.
- Readiness checks are observable.
- Idempotency claim/replay/conflict counts are observable.
- Dry-run request counts are observable.
- Blocked dispatch counts are observable.
- Provider egress remains zero.
- Live dispatch remains zero.
- No raw transcript is logged.
- No audio content is logged.
- No phone cleartext is logged.
- Alerting is planned for readiness blockers.
- Alerting is planned for provider egress attempts.
- Alerting is planned for live dispatch attempts.

Do not store raw payloads as observability evidence.
