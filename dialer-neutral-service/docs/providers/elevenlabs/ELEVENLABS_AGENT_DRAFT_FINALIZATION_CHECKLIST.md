# ElevenLabs Agent Draft Finalization Checklist

## Current Decision

NO-GO for agent creation.

## PROVIDER-AUTO-6 Gate Result

Agent creation was not attempted because the exact no-call provider mutation approval phrase was not
received.

## Required Before Agent Creation

- Final agent name approved.
- Voice selected and approved.
- Opening script approved.
- Consent/compliance wording approved.
- Recording and retention policy approved.
- Handoff/escalation behavior approved.
- Webhook URL and authentication model approved.
- Selected DDI subset approved for association.
- Provider mutation no-call window approved.

## Current Defaults

| Field | State |
| --- | --- |
| Agent name | CEDCO D02 Staging Agent default |
| Language/accent | Spanish Colombia neutral default |
| Opening script | pending business approval |
| Recording policy | NO-GO |
| Handoff | pending |
| Webhook | pending |
| Provider egress | disabled |
| Live calls | disabled |

## Stop Conditions

- A real `agent_id` would be committed.
- Provider egress is required.
- Outbound-call is required.
- A live call is requested.
