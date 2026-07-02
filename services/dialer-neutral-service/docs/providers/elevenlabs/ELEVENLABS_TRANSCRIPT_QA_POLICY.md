# ElevenLabs Transcript QA Policy

## Default State

Transcript QA is NO-GO by default. PROVIDER-AUTO-14 validated Spanish behavior without accessing any
transcript.

## Future Approval Required

Transcript QA can only be enabled in a future controlled pilot loop after the operator types exactly:

`APPROVE_TRANSCRIPT_QA_FOR_CONTROLLED_PILOT`

That phrase does not authorize audio capture, recording, broader provider egress, batch calling, or
campaign execution.

## Requirements Before Use

- Consent wording must be approved before transcript access.
- PII redaction must run before any QA summary leaves private storage.
- Raw transcripts must stay under ignored `.local` or an approved private backend.
- Repository evidence may contain only sanitized QA summaries and aggregate findings.
- No raw transcript may be committed to GitHub, pasted into ChatGPT, or copied into PR bodies.
- Retention duration and deletion owner must be documented before transcript QA starts.

## Prohibited

- Transcript access during default metadata-only operation.
- Transcript in repo docs, test fixtures, logs, PRs, issues, or CI output.
- Transcript-derived summaries from a provider unless separately approved and redacted.
- Any transcript use without the future approval phrase.
