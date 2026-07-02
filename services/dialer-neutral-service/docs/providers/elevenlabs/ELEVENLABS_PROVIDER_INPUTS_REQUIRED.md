# ElevenLabs Provider Inputs Required

## Human Inputs Now Required

- Old ElevenLabs account API key, only as local runtime env when the inventory
  loop starts.
- New ElevenLabs account API key, only as local runtime env when the provisioning
  loop starts.
- Telyaco SIP host.
- SIP username.
- SIP password.
- DDI list.
- Allowed caller IDs.
- Whether DDI are currently bound to the old ElevenLabs account.
- Selected DDI subset for migration.
- Desired agent name.
- Voice selection.
- Opening script.
- Escalation/handoff behavior.
- Call recording policy.
- Future webhook URL.
- Consent/compliance rules.
- Final selected DDI subset for provider mutation, if different from private shortlist-only planning.
- Explicit no-call-to-mutation transition approval.

## Handling Rules

- No values in Git.
- No values in ChatGPT/Codex prompts.
- No values in PR bodies or issues.
- No provider egress yet.
- No real calls yet.
- No ElevenLabs real calls yet.
- No Telyaco real calls yet.

## Next Safe Loop

The next provider loop may collect these values only through an approved runtime
secret path. It must stop before live calls unless first-call approval is
explicitly granted.

Before provider mutation, a human must approve the DDI subset, agent spec,
recording policy, handoff behavior, and first-call runbook.

PROVIDER-AUTO-4 may create private shortlist and selected-subset files under `.local`, but no real
provider values are allowed in Git and no provider mutation is authorized.
