# ElevenLabs No-Call Mutation Window Plan

## Purpose

Define the future provider mutation window while keeping calls disabled.

## Current State

NO-GO. This plan is not an approval.

## PROVIDER-AUTO-6 Gate Result

The no-call mutation window was not opened. No agent creation, phone import, phone association,
outbound-call request, provider egress, SIP register/auth, or live call occurred.

## Future Window Scope

Allowed only after explicit human approval:

- Create one approved agent.
- Import or configure the selected DDI/SIP record.
- Associate the future phone-number record to the future agent.
- Re-run read-only inventory to confirm count changes.

Still prohibited during the no-call mutation window:

- Outbound-call endpoint use.
- Provider egress for calls.
- Live calls.
- SIP register/auth unless a separate telecom gate authorizes it.
- Public firewall or Nginx changes.

## Required Exit Evidence

- Agent count changed as expected, count-only.
- Phone-number count changed as expected, count-only.
- No outbound-call executed.
- Provider egress remains disabled.
- Live calls remain disabled.
- No secrets or provider values committed.

## PROVIDER-AUTO-7 Window Result

The phone import no-call window was approved and executed once.

| Item | Result |
| --- | --- |
| Approved operation | selected DDI phone import only |
| Provider endpoint | `POST /v1/convai/phone-numbers` |
| Outbound-call endpoint | not called |
| Phone import result | blocked by `conflict_or_already_exists` |
| Old account mutation | not executed |
| Delete/release old phone | not executed |
| Live calls | not executed |

No retry should occur until the selected DDI binding conflict is resolved manually.

## PROVIDER-AUTO-8 Window Result

The selected DDI binding conflict was resolved through an approved old-account single-resource
release, followed by an approved no-call import retry into the new account.

| Item | Result |
| --- | --- |
| Diagnostic approval | received |
| Release/delete schema | confirmed single resource |
| Release approval | received |
| Old account mutation | executed for one selected DDI only |
| Bulk mutation | not executed |
| Import retry approval | received |
| Phone import retry | succeeded |
| New account verification | agents=1, phone_numbers=1 |
| Outbound-call endpoint | not called |
| Provider egress for calls | not used |
| Live calls | not executed |

The no-call mutation window is closed. Any future call, provider-egress, SIP registration, phone
update, or additional delete/release requires a separate approval gate.
