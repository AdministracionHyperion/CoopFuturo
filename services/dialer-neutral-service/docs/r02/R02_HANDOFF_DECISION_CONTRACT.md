# R02 Handoff Decision Contract

Handoff decisions are represented as sanitized references:

- `ai`: route to agent flow.
- `human`: route to human queue reference.
- `pbx`: route to PBX route reference.
- `missed`: record missed-call metadata.
- `invalid`: reject or quarantine event.

Transfer-to-number remains disabled until a future explicit approval. The current contract does not
store or expose numbers.
