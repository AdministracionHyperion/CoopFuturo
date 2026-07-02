# ElevenLabs Agent Spec Draft

## Status

Draft only. No real ElevenLabs agent is created by this document.

## Default Draft

| Field | Draft |
| --- | --- |
| Agent name | CEDCO D02 Staging Agent |
| Language/accent | Spanish Colombia neutral |
| Opening script | placeholder pending business approval |
| Recording policy | NO-GO until compliance approval |
| Handoff behavior | manual handoff pending |
| Webhook URL | pending |
| Provider egress | disabled |
| Live calls | disabled |

## PROVIDER-AUTO-4 Update

The no-call provisioning plan keeps this agent spec in draft state. Creating the agent in the new
ElevenLabs account remains blocked until a human approves the DDI subset, recording policy, handoff
behavior, webhook plan, provider mutation, provider egress, and first controlled call runbook.

## Required Human Approval

- Final agent name.
- Voice selection.
- Approved opening script.
- Approved consent and compliance copy.
- Recording policy.
- Escalation and handoff behavior.
- Future webhook URL.
- Allowed caller IDs.
- DDI subset selected for migration.
- Explicit provider mutation approval.
- Explicit first-call approval.

## Stop Conditions

- A real `agent_id` would be committed.
- A provider mutation is required before approval.
- A live call is requested before first-call approval.
- SIP auth/register is requested before a dedicated telecom loop.
