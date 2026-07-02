# Telyaco DDI Import Plan

This plan records the future input contract for importing Telyaco DDI/SIP
material into the ElevenLabs provider flow. It contains no live values.

## Required Human Inputs

- Telyaco SIP host.
- SIP username.
- SIP password.
- DDI list.
- Allowed caller IDs.
- Confirmation of whether DDI are currently attached to the old ElevenLabs
  account.
- Allowed test destination for the first controlled call.

## Allowed Output

- Sanitized inventory counts.
- DDI candidate category counts.
- Ref names for future Secret Manager entries.
- Validation status.
- Missing-input list.

## Prohibited Output

- SIP password.
- Full DDI values.
- Real phone numbers.
- `phone_number_id` values.
- Telyaco username or domain values in versioned evidence.
- Raw provider response payloads.
- Call logs, audio, or transcripts.

## PROVIDER-AUTO-3 Status

DDI candidate extraction is private/local only. The future import plan requires a human-selected DDI
subset and explicit provider mutation approval before any number import or reassignment.

## PROVIDER-AUTO-4 Status

A private shortlist can be generated under `.local/ddi-candidates`. Versioned evidence may record
only the selection mode and selected count. Importing or configuring DDI in the new account remains
NO-GO until the operator explicitly approves provider mutation, provider egress, and the first-call
runbook.

## Default State

- Provider egress: false.
- Live calls: false.
- SIP real: false.
- Telyaco real: false.
