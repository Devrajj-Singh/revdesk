# 02 — Scope and Release Plan

## MVP — build this first

- Supabase Auth sign-in, email verification, and password recovery.
- Workspace creation, member invitation, membership, and role checks.
- Leads, contacts, companies, deals, pipeline stages.
- Activities and tasks.
- Dashboard analytics based on real persisted records.
- CSV lead import with preview and export.
- Audit trail for key changes.
- Responsive desktop-first application shell.
- Cross-tenant security tests and deployed demo.

## V1 — after MVP is stable

- AI lead summaries.
- AI follow-up drafts with human review.
- Public lead-intake API with scoped API keys.
- Outbound webhooks with signatures, delivery logs, and retries.
- Durable background jobs for imports and webhook delivery.
- Better analytics and a polished onboarding experience.

## Later / optional

- Calendar integration.
- Gmail/Outlook integration and sending after explicit user approval.
- Custom fields and multiple pipelines.
- Advanced duplicate matching.
- CRM data enrichment from compliant providers.
- Billing and subscription management.
- SSO, SCIM, advanced audit exports, and enterprise controls.

## Explicit non-goals

- Bulk outbound email marketing or spam tooling.
- LinkedIn scraping or automated account actions.
- Autonomous AI that sends messages or changes records without approval.
- Full telephony/contact-center functions.
- Full accounting, invoice, or payment processing.
- Native iOS/Android apps.
- Salesforce/HubSpot feature parity.
- Regulated-industry compliance certification claims.

## Scope control rule

Every new feature must answer: (1) Which target user has this problem? (2) Which workflow does it improve? (3) What acceptance test proves it works? (4) Does it delay a core workflow? If it does not support the target demo workflow, move it to Later.
