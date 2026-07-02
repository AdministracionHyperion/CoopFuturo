# ElevenLabs R02 Functional Call QA

QA status: `FUNCTIONAL_FLOW_PASS_WITH_WARNINGS`.

## Redacted Transcript QA

Raw transcript was written only to ignored `.local/r02-functional-call/transcript.private.json`.
No raw transcript is committed. The versioned QA evidence contains only the following sanitized
classification:

| Criterion | Result |
| --- | --- |
| Transcript available | yes |
| Greeting correct | yes |
| Spanish Colombia | yes |
| Professional tone | yes |
| Intent identified | yes |
| Appointment flow handled | yes |
| Availability handling | not fully evaluated |
| Availability invented | no |
| Handoff offered or acknowledged | no |
| Sensitive data requested | no |
| Provider/internal terms mentioned | no |
| Closing correct | yes |

## Interpretation

The agent handled the core appointment intent and did not invent availability or request sensitive
data. The result remains with warnings because the handoff path was not reached and the availability
branch was not conclusively tested.

Audio remains out of scope: no audio file was downloaded, opened or played.

