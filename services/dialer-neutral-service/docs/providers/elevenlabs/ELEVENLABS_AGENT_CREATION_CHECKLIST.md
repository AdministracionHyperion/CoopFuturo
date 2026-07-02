# ElevenLabs Agent Creation Checklist

This checklist defines the human-owned inputs required before creating a real
ElevenLabs agent. It does not create or configure an agent.

## Inputs Required

- Desired agent name.
- Voice selection.
- Opening script.
- Escalation/handoff behavior.
- Call recording policy.
- Webhook URL future state.
- Consent and compliance rules.
- Allowed caller IDs.
- Owner approval for provider egress.
- Selected DDI subset.
- Explicit provider mutation approval.

## Safety Gates

- Provider mode remains disabled until explicit activation.
- Provider egress remains false until approved.
- Live calls remain false until the first-call runbook.
- `agent_id` values must not be committed.
- `phone_number_id` values must not be committed.
- API keys must not be pasted into prompts, docs, logs, or issues.

## Validation Before First Call

- Agent config is represented by refs, not values.
- SIP/DDI refs resolve only in approved runtime.
- Webhook sanitizer is ready.
- Idempotency is durable.
- Rollback is documented.
- One synthetic dry-run still passes after provider configuration is staged.
- Agent spec draft has been reviewed and approved by the business owner.
