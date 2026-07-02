# ElevenLabs / SIP / DDI Flow

Adapter detectado:

- `adapters/secondary/elevenlabs/elevenlabs_call_provider.py`

Endpoint conceptual de proveedor:

- `POST https://api.elevenlabs.io/v1/convai/sip-trunk/outbound-call`

Payload conceptual:

```json
{
  "agent_id": "<AGENT_ID>",
  "agent_phone_number_id": "<PHONE_NUMBER_ID>",
  "to_number": "<PHONE_E164_REDACTED>",
  "conversation_initiation_client_data": {
    "dynamic_variables": {
      "key": "value"
    }
  }
}
```

DDI / SIP:

- Los DDIs se modelan como phone numbers de ElevenLabs.
- La seleccion puede venir de ASR (`ASR_API_URL`) o fallback estatico (`FALLBACK_DDI_PHONE_NUMBER_ID`).
- Existe soporte para importar SIP phone numbers en ElevenLabs.
- Variables conceptuales SIP: `SIP_DOMAIN`, `SIP_USERNAME`, `SIP_PASSWORD`, `SIP_TRANSPORT`, `SIP_PORT`.

Retries:

- Se reintenta connection error y rate limit.
- No se reintenta timeout del outbound-call porque no es idempotente.

No se copiaron IDs reales, numeros reales ni credenciales.
