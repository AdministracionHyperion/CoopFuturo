# ElevenLabs Phone Import Precheck

## Current Decision

PROVIDER-AUTO-8 resolved the selected DDI old-account binding and completed the approved no-call
phone import retry.

NO-GO remains in effect for outbound-call, provider egress for calls, SIP register outside the
ElevenLabs import flow, live calls, bulk mutation, and any additional phone update or delete.

## PROVIDER-AUTO-6 Gate Result

Phone import was not attempted because the exact no-call provider mutation approval phrase was not
received.

## PROVIDER-AUTO-7 Schema Confirmation

The official ElevenLabs API reference confirms `POST /v1/convai/phone-numbers` for importing phone
numbers and the SIP trunk request body `CreateSIPTrunkPhoneNumberRequestV2`.

Confirmed SIP trunk fields used by the no-call tooling:

- `phone_number`
- `label`
- `provider=sip_trunk`
- `agent_id`
- `outbound_trunk_config.address`
- `outbound_trunk_config.transport`
- `outbound_trunk_config.media_encryption`
- `outbound_trunk_config.credentials.username`
- `outbound_trunk_config.credentials.password`

The response is expected to include `phone_number_id` on success.

## PROVIDER-AUTO-7 Result

Phone import was attempted after the exact approval phrase was received. The provider returned a
conflict/already-exists class result. No phone number was created in the new account.

| Item | Result |
| --- | --- |
| Approval phrase received | yes |
| Schema confirmed | yes |
| Phone import attempted | yes |
| Phone imported | no |
| Phone number ID stored | no |
| Agent association attempted | yes, in import payload |
| Agent association result | not completed, import failed |
| New account read-only verification | agents=1, phone_numbers=0 |
| Blocker class | `conflict_or_already_exists` |

The operational interpretation was confirmed in PROVIDER-AUTO-8: the selected DDI was still bound
to the old ElevenLabs account.

## PROVIDER-AUTO-8 Binding Resolution

Read-only old-account diagnostic was executed only after the exact diagnostic approval phrase was
received. The old ElevenLabs API key was entered locally and used only in memory.

| Item | Result |
| --- | --- |
| Diagnostic approval received | yes |
| Old account selected DDI binding found | yes |
| Old account selected DDI unique match | yes |
| Old account phone candidates observed | 2630 |
| Provider category | `sip_trunk` |
| Assigned in old account | yes |
| Private backup created | yes, ignored `.local` only |
| Release/delete schema confirmed | `DELETE /v1/convai/phone-numbers/:phone_number_id` |
| Release approval received | yes |
| Old selected DDI release attempted | yes |
| Old selected DDI release result | succeeded |
| Old account phone candidates after release | 2629 |
| Remaining selected DDI matches in old account | 0 |
| Release scope | single selected DDI only |
| Bulk mutation executed | no |

## PROVIDER-AUTO-8 Import Retry

The no-call import retry was executed only after the exact import retry approval phrase was received.
The new ElevenLabs API key and Telyaco SIP metadata were entered locally and used only in memory.

| Item | Result |
| --- | --- |
| Import retry approval received | yes |
| Phone import retry attempted | yes |
| Phone import retry result | succeeded |
| Phone number ID stored | private `.local` only |
| Agent association attempted | yes, in import payload |
| Agent association result | requested in import payload |
| New account read-only verification | agents=1, phone_numbers=1 |
| Blocker class | none |

## Selected Subset

- Selected count: 1.
- Provider category: `sip_trunk`.
- Values: private `.local` only.
- Git exposure: none.

## Prohibited After PROVIDER-AUTO-8

- Updating any phone number without a future approval gate.
- Deleting or releasing any additional old-account phone resource.
- Bulk phone-number mutation.
- SIP register/auth outside the ElevenLabs import flow.
- Outbound-call endpoint use.
- Provider egress for calls.
- Live calls.
