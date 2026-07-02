# ElevenLabs Selected DDI Private Handoff

## Purpose

Record how the selected DDI subset is handed off without committing real phone numbers or provider
identifiers.

## Private Files

- `.local/ddi-candidates/selected-ddi-subset.private.json`
- `.local/ddi-candidates/ddi-candidate-shortlist.private.json`
- `.local/ddi-candidates/old-phone-candidates.private.json`

These files are ignored by Git and may contain real DDI/provider values for operator review.

## Sanitized State

| Item | Value |
| --- | --- |
| Selection mode | `first_n` |
| Selected count | 1 |
| Provider type category | `sip_trunk` |
| Country/region category | `country_code_57` |
| Agent association category | assigned |

## Handoff Rules

- Do not paste selected DDI values into prompts, PRs, issues, or docs.
- Do not commit provider IDs.
- Do not print the private selected subset in terminal logs.
- Any future mutation loop must read selected values from a local approved path.
- Any future mutation loop must still stop before outbound-call and live calls.

## PROVIDER-AUTO-6 Gate Result

The selected DDI remained private-only. No API key, SIP metadata, provider mutation, agent creation,
or phone import was attempted because the exact approval gate phrase was not received.

## PROVIDER-AUTO-7 Update

The selected DDI was used only from the ignored private file during an approved no-call import
attempt. The import did not create a phone number and returned a conflict/already-exists class
blocker.

Selected DDI values remain private only. No phone value, provider phone identifier, new phone
identifier, or agent identifier was committed.

Next operator handoff must resolve the old-account/provider binding status out of band before any
additional import attempt.

## PROVIDER-AUTO-8 Update

The selected DDI remained private-only while resolving the old-account binding. Diagnostic,
single-resource release, and import retry steps read the selected DDI only from ignored `.local`
files.

| Item | Result |
| --- | --- |
| Selected count | 1 |
| Old-account binding found | yes |
| Old-account unique match | yes |
| Private backup created | yes |
| Release executed | yes, single selected DDI only |
| Import retry executed | yes |
| New phone number ID stored | private `.local` only |
| Values committed | no |

No phone value, provider phone identifier, new phone identifier, SIP username, SIP password, API key,
or agent identifier was committed.

## PROVIDER-AUTO-9 Update

Post-import readiness used the selected DDI, agent ID, and phone number ID only from ignored
`.local` files. The provider runtime refs bundle was created locally for future runtime handoff and
was not committed.

| Item | Result |
| --- | --- |
| Selected DDI present | yes |
| Agent ID present | yes, private only |
| Phone number ID present | yes, private only |
| Agent-phone association | associated=true |
| Runtime refs private bundle | created under ignored `.local` |
| Runtime refs committed | no |
| Values committed | no |

The selected DDI value, provider phone identifier, new phone identifier, SIP username, SIP password,
API key, and agent identifier remain private-only.
