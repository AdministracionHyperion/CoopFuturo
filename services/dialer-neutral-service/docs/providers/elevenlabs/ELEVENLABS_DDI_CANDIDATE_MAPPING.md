# ElevenLabs DDI Candidate Mapping

## Purpose

Map old-account phone-number inventory into a private DDI candidate list without committing phone
numbers, provider identifiers, labels, SIP values, or raw provider payloads.

## Private Outputs

- `.local/ddi-candidates/old-phone-candidates.private.json`
- Optional raw provider inventory under `.local/provider-inventory-private`

These files are local-only and ignored by Git. They may contain real phone numbers and provider
identifiers for operator review.

## Versioned Evidence

Versioned evidence may include only:

- Total candidate count.
- Provider type counts.
- Country or region hint counts.
- Agent-association counts.
- Inbound/outbound support counts.
- Trunk-presence counts.
- Telyaco correlation result as a category.

Versioned evidence must not include:

- Real phone numbers.
- Provider phone identifiers.
- Agent identifiers.
- SIP username, domain, or password values.
- API keys or key previews.

## Current Safe Flow

1. Run read-only old-account inventory.
2. Extract private DDI candidates under `.local/ddi-candidates`.
3. Generate a redacted summary for infra evidence.
4. Compare only redacted Telyaco metadata categories.
5. Stop before any provider mutation, DDI import, agent creation, SIP register, or live call.

## PROVIDER-AUTO-4 Private Selection Flow

The private analyzer creates:

- `.local/ddi-candidates/ddi-candidate-analysis.private.json`
- `.local/ddi-candidates/ddi-candidate-shortlist.private.json`
- `.local/ddi-candidates/selected-ddi-subset.private.json`

The default safe mode is `shortlist_only`, which creates a private shortlist but no final DDI
selection. A future operator-approved run can select up to five candidates for staging import
planning, still private-only and still no provider mutation.
