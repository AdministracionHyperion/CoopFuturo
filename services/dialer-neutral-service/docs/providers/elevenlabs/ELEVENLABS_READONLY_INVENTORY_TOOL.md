# ElevenLabs Read-Only Inventory Tool

`scripts/elevenlabs-readonly-inventory.py` performs a no-secrets read-only inventory of an
ElevenLabs account. It does not create agents, import phone numbers, call outbound endpoints, or
modify provider state.

## Safety Properties

- Prompts for the API key with `getpass`.
- Uses the key only in memory.
- Never prints the key.
- Never writes the key.
- Uses GET only.
- Blocks paths containing mutation or outbound-call markers.
- Redacts phone numbers, `agent_id` values, `phone_number_id` values, SIP values, and secret fields
  from sanitized output.
- Optional private output is restricted to `.local/provider-inventory-private`.
- Optional private DDI candidate output is restricted to `.local/ddi-candidates`.
- Sanitized DDI candidate output contains only counts and categories.

## Example

```powershell
python scripts/elevenlabs-readonly-inventory.py `
  --account-label old `
  --write-private-local `
  --sanitized-output C:\Users\pc\Desktop\hyperion-infra\.local\provider-inventory-sanitized\old-elevenlabs.sanitized.json
```

Candidate extraction:

```powershell
python scripts/elevenlabs-readonly-inventory.py `
  --account-label old `
  --extract-phone-candidates `
  --private-candidates-output .local\ddi-candidates\old-phone-candidates.private.json `
  --sanitized-candidates-output C:\Users\pc\Desktop\hyperion-infra\.local\provider-inventory-sanitized\old-ddi-candidates.sanitized.json
```

The operator enters the API key in the terminal prompt. Do not paste API keys into Git, issues,
reports, or Codex/ChatGPT prompts.
