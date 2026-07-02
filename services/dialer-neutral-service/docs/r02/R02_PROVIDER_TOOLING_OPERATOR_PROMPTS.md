# R02 Provider Tooling Operator Prompts

Status: operator-facing prompts localized to Spanish.

Scope:

- Twilio + ElevenLabs read-only inventory.
- ElevenLabs/Twilio number and agent sync tooling.
- ElevenLabs Twilio import schema retry tooling.
- Controlled inbound call tooling.
- Functional inbound call QA tooling.
- Legacy ElevenLabs no-call provider tooling.

Operator behavior:

- Sensitive prompts are displayed in Spanish.
- Credentials are requested only through terminal input.
- Credentials are not printed.
- Credentials are not stored in Git.
- Credentials are not written to `.env`.
- Approval phrases remain exact machine-readable gates.
- Sanitized output must not include full phone numbers, provider IDs, API keys, auth tokens,
  transcripts or audio.

Examples of expected prompt classes:

- `Ingresa el Account SID de Twilio:`
- `Ingresa el Auth Token de Twilio:`
- `Ingresa la API key de ElevenLabs:`
- `Frase de aprobacion:`
- `Frase de autorizacion del llamante:`

Regression guard:

- `src/Dialer/tests/unit/test_hardening_repository_guards.py` fails if critical provider-tool
  prompts regress to English strings such as `Enter Twilio`, `Approval phrase`,
  `Caller authorization phrase`, `Unexpected behavior` or `(yes/no)`.
