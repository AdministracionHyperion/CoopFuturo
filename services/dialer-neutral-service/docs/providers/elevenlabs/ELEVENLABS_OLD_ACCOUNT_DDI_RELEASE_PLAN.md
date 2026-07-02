# ElevenLabs Old Account DDI Release Plan

## PROVIDER-AUTO-8 Resolution Route

The selected DDI conflict was resolved by releasing the single selected DDI from the old ElevenLabs
account, then retrying the no-call import into the new account.

| Route | Result |
| --- | --- |
| Manual support required | no |
| Old account release/delete required | yes |
| Alternate DDI required | no |
| Schema uncertain | no |

## Diagnostic Evidence

| Item | Result |
| --- | --- |
| Diagnostic approval phrase | received |
| Old API key handling | memory-only |
| Selected DDI private file found | yes |
| Agent private file found | yes |
| Old selected DDI binding found | yes |
| Old selected DDI unique match | yes |
| Provider category | `sip_trunk` |
| Old account candidate count before release | 2630 |
| Assigned in old account | yes |
| Private metadata backup | created under ignored `.local` |

## Release Schema

| Item | Result |
| --- | --- |
| Method | `DELETE` |
| Path | `/v1/convai/phone-numbers/:phone_number_id` |
| Scope | single selected phone-number resource |
| Bulk operation | no |
| Agent deletion | no |
| Outbound-call path | no |

## Release Result

| Item | Result |
| --- | --- |
| Release approval phrase | received |
| Release attempted | yes |
| Release result | succeeded |
| Old account candidate count after release | 2629 |
| Remaining selected DDI matches | 0 |
| Mutation scope | single selected DDI only |

## Import Retry Result

| Item | Result |
| --- | --- |
| Import retry approval phrase | received |
| New API key handling | memory-only |
| Telyaco SIP metadata handling | memory-only |
| Phone import retry attempted | yes |
| Phone import retry result | succeeded |
| Phone number ID storage | ignored `.local` only |
| New account read-only verification | agents=1, phone_numbers=1 |

## Safety

- Outbound-call endpoint called: no.
- Provider egress for calls: no.
- Live calls: no.
- SIP register/auth attempted outside ElevenLabs import: no.
- Bulk mutation executed: no.
- API keys committed: no.
- Phone numbers committed: no.
- Provider IDs committed: no.
- SIP password exposed: no.
- Real `.env` created: no.
