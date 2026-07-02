# Post-call Outcome Sanitization

`RecordCallOutcomeUseCase` now sanitizes webhook payload data before merging
anything into `calls.outcome_data`.

Removed from persistent outcome data:

- Raw payload.
- Raw transcript or transcript body.
- Audio base64.
- Audio URL or recording URL.
- Phone and email.
- Document numbers.
- Token, API key, secret or password fields.
- Sensitive metadata keys.

Allowed examples:

- `conversation_id`.
- `status`.
- Duration fields.
- Safe summary.
- Safe outcome/disposition/handoff/reason.
- Sanitized metadata.
- Sanitized AMD result.

The original webhook payload may still be used in-memory for status derivation,
optional storage upload and AMD classification, but it is not persisted raw.
