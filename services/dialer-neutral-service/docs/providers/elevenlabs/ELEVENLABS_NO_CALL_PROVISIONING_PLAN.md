# ElevenLabs No-Call Provisioning Plan

## Status

Planning only. No provider mutation, agent creation, phone-number import, outbound-call request, SIP
register, provider egress, or live call is authorized by this document.

## Planned Provider Mutations For A Future Approved Loop

- Create the approved CEDCO D02 agent in the new ElevenLabs account.
- Import or configure the human-selected DDI subset in the new account.
- Associate future `phone_number_id` values to the future agent.
- Configure the future webhook after the public ingress design is approved.
- Configure compliance, consent, recording, retention, and handoff policy.

## Current Provider State

- Old account DDI candidates: available only in private `.local` files.
- New account agents: count-only evidence says none at last inventory.
- New account phone numbers: count-only evidence says none at last inventory.
- Selected DDI subset: one private candidate selected for planning; only count-only evidence may be
  committed.

## Required Approvals Before Any Mutation

- DDI subset approval.
- Agent spec approval.
- Recording and compliance approval.
- Provider mutation approval.
- Provider egress approval.
- First controlled call approval.

## Stop Conditions

- A real phone number or provider identifier would be written to Git.
- An API key would be stored or printed.
- A provider mutation endpoint would be called.
- The outbound-call endpoint would be called.
- SIP register/auth would be attempted.
- A live call would be attempted.
