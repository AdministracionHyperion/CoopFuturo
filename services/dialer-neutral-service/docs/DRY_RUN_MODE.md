# Dry-run Mode

Dry-run validates the Hyperion contract without dial-out.

Guarantees:

- No provider object is read or invoked.
- No ElevenLabs API call is made.
- No phone number is accepted.
- No provider id is accepted.
- No DB write is required.
- Response always reports `would_call_provider=false` and `provider_egress=false`.

The endpoint is suitable for contract tests and integration rehearsals only.
It is not a hidden live-dispatch mode.
