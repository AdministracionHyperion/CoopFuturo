# Dialer AI API -- OpenAPI spec

`openapi.json` is the OpenAPI 3.x specification for every endpoint this
service exposes. It is **auto-generated** from the FastAPI routes at
runtime; do NOT edit it by hand -- re-generate it instead:

```powershell
curl http://localhost:8080/openapi.json -o docs/openapi.json
```

## How to consume this file

The file is self-contained. Hand it to anyone who needs to integrate
with the Dialer and they have several options, no running server needed:

### Browser-based viewers

- **Swagger Editor** -- https://editor.swagger.io/
  `File -> Import File` -> pick `openapi.json` -> get the interactive UI.
- **ReDoc Preview** -- https://redocly.github.io/redoc/
  Drag the file onto the page.

### Tools (generate requests / SDKs)

- **Postman** / **Insomnia** / **Bruno**: import the file to turn every
  endpoint into a ready-to-send request, complete with schemas.
- **openapi-generator-cli**: `npx @openapitools/openapi-generator-cli
  generate -i openapi.json -g python -o ./client` produces a typed
  Python client. Change `-g` to `typescript-axios`, `go`, `java`, etc.

### Stakeholder-friendly HTML (offline)

```powershell
npx @redocly/cli build-docs docs/openapi.json --output docs/index.html
```

Ship the resulting `index.html` on its own -- double-click to open in
any browser, no backend required.

## Current coverage snapshot

- 31 endpoints
- 9 tags (`meta`, `auth`, `webhooks`, `campaigns`, `agents`, `ddis`,
  `calls`, `scheduler`, `analytics`)
- 30/31 endpoints have rich descriptions; the only summary-only one is
  the trivial `GET /`.

For live docs while developing, keep using
`http://localhost:8080/docs` (Swagger UI) or `/redoc`.
