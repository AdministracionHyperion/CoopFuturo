# ElevenLabs Provider Mutation Go/No-Go

## Current Decision

NO-GO.

## PROVIDER-AUTO-5 Update

One private DDI candidate is selected for staging planning, but provider mutation remains NO-GO. The
selected value is stored only in `.local/ddi-candidates/selected-ddi-subset.private.json` and is not
versioned.

## Reasons

- Selected DDI subset is not human-approved for provider mutation.
- Agent spec is still draft.
- Recording policy is not approved.
- Handoff behavior is not approved.
- Webhook URL is pending.
- Provider egress is still disabled.
- First controlled call is not approved.

## Minimum GO Inputs

- Approved DDI subset.
- Approved agent spec.
- Approved compliance and recording policy.
- Approved handoff behavior.
- Approved provider mutation window.
- Approved provider egress window.
- Approved first-call runbook.

## Safety Invariants

- No API keys in Git.
- No phone numbers in Git.
- No provider IDs in Git.
- No SIP password in Git.
- No outbound-call before approval.
- No live calls before approval.
