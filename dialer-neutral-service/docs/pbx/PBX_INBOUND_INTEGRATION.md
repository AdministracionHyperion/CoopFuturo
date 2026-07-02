# PBX Inbound Integration

R02 PBX integration is a fallback/handoff/router boundary only.

Implemented:
- Synthetic PBX inbound payload normalization.
- Signature, replay and idempotency handling through the R02 inbound boundary.
- PII/provider reference sanitization.
- Routing to `inbound_to_pbx` when PBX fallback is requested and enabled.

Not connected:
- FreeSWITCH real.
- Kamailio real.
- SIP trunk real.
- PBX provider webhook real.
- Calls.

PBX-redirige is being versioned separately as a sanitized repository for fallback/handoff evaluation.
