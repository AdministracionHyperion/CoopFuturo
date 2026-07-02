# ElevenLabs Traefik Public Webhook Staging

## Ingress Model

D02-AUTO-21A uses Traefik as the active public ingress. Nginx was not changed.

The Traefik route is dedicated to the D02 webhook path and has higher priority than the existing
public fallback. Wrong webhook paths are routed to the staging dialer without rewrite so they return
a rejection instead of falling through to a generic public app route.

## Controls

- TLS through the existing Traefik HTTPS entrypoint.
- Dedicated host rule and dedicated webhook path.
- POST-only acceptance at the exact route.
- HMAC signature verification by the dialer endpoint.
- Timestamp tolerance by the dialer endpoint.
- Replay guard by the dialer endpoint.
- Idempotency guard by the dialer endpoint.
- Metadata-only sanitizer before any response evidence.
- Traefik request body limit.
- Traefik rate limit middleware.
- No request body logging configured.
- No wildcard route.
- No generic proxy.

## Rollback

Rollback was validated by disabling the Traefik dynamic route and setting public webhook mode back to
false. The public signed POST was then rejected. The route was restored after rollback validation and
validated again with a synthetic signed POST.

The rollback leaves provider egress and live calls false.

