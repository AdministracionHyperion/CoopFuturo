# ElevenLabs Account Migration Plan

This plan is a no-secrets handoff for moving from an old ElevenLabs account to a
new account. It does not authorize provider egress or live calls.

## Required Human Inputs

- Old ElevenLabs account API key, only as local runtime environment material
  when the inventory loop starts.
- New ElevenLabs account API key, only as local runtime environment material
  when the provisioning loop starts.
- Confirmation of whether existing DDI/phone numbers are bound to the old
  account.
- Desired migration window.
- Owner approval for any future provider egress.

## Migration Steps

1. Run old-account inventory with provider egress explicitly approved for
   inventory only.
2. Export only sanitized inventory fields: counts, capability names, and missing
   references.
3. Do not export transcripts, audio, call logs, secrets, API keys, or raw phone
   identifiers into the repo.
4. Provision the new account with approved refs and sanitized configuration.
5. Validate sandbox readiness without live calls.
6. Keep live calls blocked until the first-call runbook is approved.

## Stop Conditions

- API key appears in a prompt, log, repo, PR body, or issue.
- Provider egress is requested before approval.
- A real `agent_id`, `phone_number_id`, SIP credential, DDI, audio, transcript,
  or call log is needed.
