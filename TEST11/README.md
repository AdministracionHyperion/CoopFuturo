# TEST11 - ElevenLabs post-call to WhatsApp prototype

This folder is a local prototype only. It is now safe-by-default:

- No real credentials are stored in this folder.
- Webhooks require `WEBHOOK_SECRET` and a valid `ElevenLabs-Signature`.
- ElevenLabs WhatsApp sends are blocked unless `ENABLE_ELEVENLABS_WHATSAPP_SEND=true`.
- WhatsApp Web RPA is blocked unless both `ENABLE_WHATSAPP_RPA=true` and `WHATSAPP_RPA_CONFIRM_SEND=true`.
- Agent mutation is blocked unless `ALLOW_ELEVENLABS_AGENT_MUTATION=true`.
- Read-only ElevenLabs checks are blocked unless `ALLOW_ELEVENLABS_READONLY_API=true`.

## Local setup

```bash
pip install -r requirements.txt
copy .env.example .env
python setup_webhook.py
python webhook_server.py
```

Default server binding is local-only:

```env
WEBHOOK_HOST="127.0.0.1"
WEBHOOK_PORT="8000"
```

## Required webhook security

Configure ElevenLabs webhook auth with HMAC and store the secret locally:

```env
WEBHOOK_SECRET="local-secret-value"
```

Unsigned requests to `/webhooks/post-call` are rejected.

## Explicit live flags

Keep these false unless there is explicit approval:

```env
ENABLE_ELEVENLABS_WHATSAPP_SEND="false"
ENABLE_WHATSAPP_RPA="false"
WHATSAPP_RPA_CONFIRM_SEND="false"
ALLOW_ELEVENLABS_AGENT_MUTATION="false"
ALLOW_ELEVENLABS_READONLY_API="false"
```

## Files

- `webhook_server.py`: FastAPI webhook server, fail-closed by default.
- `whatsapp_rpa.py`: optional WhatsApp Web RPA, disabled by default.
- `setup_webhook.py`: local configuration check, no external API unless allowed.
- `setup_incall_tool.py`: optional agent PATCH script, disabled by default.
- `check_agent_config.py`: optional read-only agent check, disabled by default.
- `test_flow.py`: local request test helper.
