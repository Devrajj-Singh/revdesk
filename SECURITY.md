# Security Policy

RevDesk is a portfolio product and must not be represented as independently audited or certified. Security controls are implemented as engineering practices and must be tested before any real business data is used.

## Reporting a vulnerability

For a public repository, use GitHub's private vulnerability reporting if enabled. Do not publish exploit details or sensitive data in a public issue. For a private portfolio repository, contact the repository owner privately.

## Security baseline

- Never commit secrets or real customer data.
- Keep Supabase secret keys, database credentials, AI provider keys, API-key peppers, and webhook-encryption keys on the server only.
- Verify JWT signature, issuer, audience (where configured), expiry, and signing algorithm using a trusted library and Supabase JWKS.
- Enforce workspace membership and role permissions in FastAPI for every protected operation.
- Enable PostgreSQL RLS on tenant-owned tables and test both permitted and denied access.
- Apply rate limits and payload limits to public lead intake, authentication-adjacent, CSV, and AI endpoints.
- Validate file types and sizes if attachment support is ever added; attachments are out of MVP scope.
- Log security-relevant events without logging passwords, access tokens, provider keys, or unnecessary PII.

## Known pre-release requirement

Before using the system with real customer records, complete the security checklist in `docs/07-security.md`, verify backups and restore, and conduct a focused authorization review. No compliance certification is claimed.
