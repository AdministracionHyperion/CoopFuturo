# ElevenLabs Agent Creation Draft Spec

## Status

Draft only. No real agent has been created.

## Draft Values

| Field | Draft value |
| --- | --- |
| Agent name | CEDCO D02 Staging Agent |
| Language/accent | Spanish Colombia neutral |
| Voice | Pending business selection |
| Opening script | Pending business approval |
| Consent copy | Pending compliance approval |
| Recording policy | NO-GO until compliance approval |
| Handoff behavior | Pending operations approval |
| Webhook URL | Pending public ingress/proxy decision |
| Provider egress | Disabled |
| Live calls | Disabled |

## Required Inputs

- Approved agent name.
- Voice selection.
- Approved opening script.
- Consent and compliance copy.
- Recording and retention policy.
- Escalation or handoff behavior.
- Future webhook URL and authentication model.
- Approved DDI subset for association.

## Prohibited In This Loop

- Real `agent_id` values in Git.
- Provider mutations.
- Outbound-call requests.
- Provider egress for calls.
- Live calls.
