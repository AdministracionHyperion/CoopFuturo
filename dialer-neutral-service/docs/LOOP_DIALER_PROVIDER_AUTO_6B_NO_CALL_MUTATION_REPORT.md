# PROVIDER-AUTO-6B Dialer Report

## Summary

PROVIDER-AUTO-6B received the exact approval phrase and created the minimum approved
ElevenLabs staging resource without any call execution. The selected DDI remains private, and
the real agent identifier is stored only under ignored `.local` provisioning output.

## Result

| Item | Result |
| --- | --- |
| Selected DDI private file | found |
| Selected count | 1 |
| Approval phrase received | yes |
| New API key handling | memory-only |
| Agent creation attempted | yes |
| Agent created | yes |
| Agent ID storage | `.local/provider-provisioning-private/` only |
| Phone import attempted | no |
| Phone imported | no |
| Phone import blocker | `sip_phone_schema_uncertain` |
| New account read-only verification | agents=1, phone_numbers=0 |

## Safety

- No old account mutation was executed.
- No delete/release action was executed.
- No outbound-call endpoint was called.
- No provider egress for calls occurred.
- No live call was made.
- No SIP register/auth was attempted outside the approved provider import path.
- No phone numbers, provider IDs, API keys, or SIP values are versioned.

## Private Files

- `.local/ddi-candidates/selected-ddi-subset.private.json`
- `.local/provider-provisioning-private/elevenlabs-agent.private.json`
- `.local/provider-provisioning-private/provider-auto-6b-private-summary.json`

These paths are ignored by Git and must remain private operator artifacts.
