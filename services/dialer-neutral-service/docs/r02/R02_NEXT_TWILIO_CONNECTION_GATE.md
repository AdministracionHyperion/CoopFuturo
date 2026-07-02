# R02 Next External Inbound Connection Gate

Current state:

- Synthetic inbound simulator: PASS.
- Real external inbound provider: NO-GO.
- PBX real route: NO-GO.
- Calls: NO-GO.
- Provider egress: false.
- Live calls: false.

Future gate:

```text
APPROVE_TWILIO_INBOUND_NUMBER_CONNECTION
```

That gate must be handled in a separate loop with credentials, number ownership, webhook exposure,
rollback and consent reviewed before any real traffic.
