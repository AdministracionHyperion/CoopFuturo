# ElevenLabs R02 Functional Inbound Call

Status: `FUNCTIONAL_FLOW_PASS_WITH_WARNINGS`.

## Scope

One inbound functional call was evaluated against the CEDCO R02 reception and appointment-flow
script. The approval for this single call and one redacted transcript QA pass was embedded in the
operator prompt.

No ElevenLabs agent, phone number, webhook, Twilio setting, Google integration or PBX runtime was
mutated.

## Result

| Check | Result |
| --- | --- |
| Embedded call approval recognized | yes |
| Embedded caller authorization recognized | yes |
| Embedded redacted transcript QA approval recognized | yes |
| Selected functional inbound call count | one |
| Twilio lookback inbound records | three, historical lookback only |
| Twilio direction | inbound |
| Twilio status | completed |
| Twilio duration | 140 seconds |
| Twilio error code | none |
| ElevenLabs conversation metadata visible | yes |
| Agent matched | yes |
| Agent answered | yes |
| Spanish response | yes |
| First message correct | yes |
| Appointment intent handled | yes |
| Availability invented | no |
| Handoff behavior | not reached |
| Transcript available | yes |
| Redacted transcript QA summary created | yes |
| Audio accessed/downloaded | no |
| Recording/audio availability observed | yes |

## Warning

The QA result is a pass with warnings because the handoff branch was not reached and availability was
not fully evaluated. The transcript was used only for this approved QA pass, stored raw under ignored
`.local`, and summarized only in redacted form.

