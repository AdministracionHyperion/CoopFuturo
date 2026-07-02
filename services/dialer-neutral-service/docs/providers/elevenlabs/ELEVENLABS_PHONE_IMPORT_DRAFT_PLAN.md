# ElevenLabs Phone Import Draft Plan

## Status

No-call planning only. Phone-number import is not authorized in this loop.

## Future Import Inputs

- Human-approved DDI subset.
- Telyaco SIP host and username through an approved secret path.
- Telyaco SIP password through an approved secret path.
- Allowed caller IDs.
- Future agent association target.
- Compliance/recording approval.

## Private Handling

- Real DDI values and provider IDs stay only under `.local/ddi-candidates`.
- Versioned evidence can record selected counts and provider category counts only.
- No Telyaco domain, username, password, phone number, `phone_number_id`, or `agent_id` is committed.

## Future Execution Gate

The next mutation loop must explicitly approve:

- New-account API key handling.
- Provider mutation.
- Phone import/configuration.
- Provider egress.
- SIP validation scope.
- First controlled call scope.
