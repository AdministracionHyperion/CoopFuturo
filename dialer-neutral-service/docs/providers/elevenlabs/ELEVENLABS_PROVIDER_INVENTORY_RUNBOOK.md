# ElevenLabs Provider Inventory Runbook

## Goal

Collect read-only account inventory for old and new ElevenLabs accounts without exposing secrets or
modifying provider state.

## Allowed

- Read-only user, workspace, agents, phone-number, and SIP metadata requests.
- Sanitized count-based evidence.
- Private local raw output under `.local/provider-inventory-private` only when explicitly approved.
- Private DDI candidate output under `.local/ddi-candidates` only when explicitly approved.

## Not Allowed

- API keys in repo files.
- API keys in prompts.
- Provider mutation.
- Agent creation.
- Phone-number import.
- Outbound call endpoints.
- Live calls.
- SIP/Telyaco calls.

## Procedure

1. Run the script for the old account if the old key is available.
2. Run the script for the new account if the new key is available.
3. Store private raw output only under `.local/provider-inventory-private`.
4. Store private DDI candidates only under `.local/ddi-candidates`.
5. Store versioned evidence only after redaction and review.
6. Stop before any provider mutation, DDI import, agent creation, or live call.

## Expected Evidence

- Account label.
- Read-only endpoint availability.
- Counts of agents and phone-number records.
- DDI candidate counts and categories only.
- Missing endpoint categories.
- Missing human inputs for Telyaco/DDI migration.
