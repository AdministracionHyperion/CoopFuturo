# ElevenLabs Spanish Validation Call Result

## PROVIDER-AUTO-14 Decision

The Spanish validation controlled call was attempted exactly once after the exact approval gates were
received. The provider accepted the request with a 2xx status class.

An earlier local input attempt was blocked before provider egress because the destination number did
not pass E.164 validation. No outbound-call request was sent during that blocked local validation
attempt.

## Gate Status

| Item | Result |
| --- | --- |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Spanish localization evidence | found |
| Recording policy | disabled |
| Webhook state | pending |
| Provider egress approval | received |
| Spanish validation call approval | received |
| Test number authorization | received |
| New ElevenLabs API key used | memory-only |
| Destination number stored | private `.local` only |
| Spanish validation call attempted | yes |
| Outbound-call endpoint called | exactly once |
| Provider request sent | yes |
| Provider accepted request | yes |
| Provider response status class | 2xx |
| Conversation/call id created | yes, private `.local` only |
| SIP call id present | no |

## Human Observation

The operator reported the following post-call observation without transcript or audio.

| Observation | Result |
| --- | --- |
| Call arrived | yes |
| Agent spoke Spanish | yes |
| First message Spanish | yes |
| Tone acceptable | yes |
| Transcript accessed | no |
| Audio accessed | no |

## Safety

- The API key was used only in the hidden local prompt.
- The destination number is stored only under ignored `.local`.
- Exactly one provider outbound-call request was sent.
- No batch, campaign, recording, webhook, transcript, or audio path was used.
- No real provider values were committed.

## Next Gate

The D02 controlled MVP Spanish voice path is validated for this one controlled call. Any additional
provider call, pilot, campaign-adjacent operation, recording change, or webhook exposure requires a
separate future approval loop.
