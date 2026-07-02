# Legacy CEDCO/R02 Reference

This folder was created from a sanitized dialer that previously carried CEDCO/R02
planning and provider-rehearsal artifacts.

Those artifacts are retained as reference material only. They are not the active
integration path for CoopFuturo.

## Active Neutral Path

- `README.md`
- `docs/PROJECT_ADAPTER_CONTRACT.md`
- `config/projects/coop-futuro.example.json`
- `src/Dialer/core/domain/inbound_project.py`
- `src/Dialer/adapters/primary/api/routes/internal_dialer.py`

## Legacy Indicators

If a file name or document mentions CEDCO, R02, D02, Twilio import, PBX, or a
historical provider gate, treat it as legacy unless it is explicitly updated in
the neutral path above.

## Migration Rule

New project behavior should be added through:

- project config;
- neutral inbound contracts;
- neutral internal dialer endpoint;
- provider adapters behind refs;
- tests that do not mention a customer name.

Do not add customer-specific logic to dialer core.
