# ElevenLabs Synthetic Resolution Rehearsal

H12 validates ElevenLabs and SIP provider refs with synthetic test-only
material. It proves the resolver boundary can count and redact resolution
status without exposing resolved values.

## Guarantees

- Synthetic resolution is test-only.
- No real Secret Manager is called.
- No real secrets are used.
- No provider egress is enabled.
- No live calls are allowed.
- No resolved values are returned in readiness.
- No resolved values are printed by the rehearsal script.

## Current Output

The rehearsal can report:

- refs declared.
- resolver mode `in_memory_test`.
- resolution available for synthetic refs.
- resolved count.
- provider egress allowed false.
- live calls allowed false.
- future dispatch blocked.

It must not report API key material, provider identifiers, SIP credentials,
webhook material or customer data.

## Next Step

H13 defines the Secret Manager adapter contract, H14 adds a GCP skeleton, and
H15 rehearses fake-client resolution. Provider egress and live calls remain
false, and H16+ is required before a concrete backend adapter can be reviewed.
