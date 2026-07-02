# WhatsApp RPA adapter

This service is a temporary bridge while there is no official WhatsApp bot/API available.

It is isolated from the dashboard and dialer services, and it is blocked by default. A real RPA send requires both:

```env
ENABLE_WHATSAPP_RPA=true
WHATSAPP_RPA_CONFIRM_SEND=true
```

The production path should remain the `webhook` adapter first, then the `official` Meta Cloud API/BSP adapter when credentials and templates are ready.
