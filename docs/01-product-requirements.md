# 01 — Product Requirements Document (PRD)

**Status:** Baseline v1.0 — implementation has not started.  
**Product:** RevDesk  
**Primary users:** B2B agency and service-business sales teams.

## 1. Product objective

Deliver a usable B2B CRM MVP that manages the complete lead-to-deal lifecycle for one organization workspace, then extend it with AI-assisted sales preparation and integration capabilities.

## 2. Functional requirements

### FR-01 — Authentication

- Users can sign up, sign in, sign out, verify email, and request a password reset through Supabase Auth.
- Protected application routes require an authenticated session.
- FastAPI validates the access token independently; frontend route protection is not sufficient.
- An account can belong to multiple workspaces, but each request operates in one explicitly selected workspace.

### FR-02 — Workspace onboarding

- A new user can create a workspace with a name and slug.
- Workspace creator becomes `owner`.
- A workspace can invite members by email with a selected role.
- Membership and invitation status are visible to authorized administrators.
- A user can switch only to a workspace of which they are an active member.

### FR-03 — Roles and authorization

- Support `owner`, `admin`, `manager`, and `sales_rep` roles.
- Authorization is enforced in FastAPI for every protected operation.
- RLS additionally limits tenant-owned rows to the active workspace context.
- Users cannot grant themselves a higher role or change another workspace's membership.

### FR-04 — Lead management

- Create, view, update, assign, archive, and search leads.
- Required: name. Optional: email, phone, company name, source, notes, assigned user, status, and tags (tags can be a later enhancement).
- Statuses: `new`, `working`, `qualified`, `unqualified`, `converted`.
- Filter by status, source, owner, and created date.
- Detect likely duplicates within the same workspace; do not silently merge records.
- Leads are paginated and sorted server-side.

### FR-05 — Companies and contacts

- Create and manage company records.
- Create and manage individual contacts.
- Contacts may be associated with a company.
- Store a primary contact method and relationship notes/activity.
- Search and filter records within the active workspace.

### FR-06 — Deal pipeline

- Create deals associated with a company and/or contact.
- Record deal name, amount, currency, expected close date, owner, and stage.
- Show deals in a Kanban pipeline and list view.
- Support stage changes with validation and an activity/audit record.
- Provide default stages: `New`, `Qualified`, `Proposal`, `Negotiation`, `Won`, `Lost`.
- Workspace admins can rename/reorder stages and preserve terminal stage semantics.

### FR-07 — Activities and notes

- Log calls, meetings, emails, notes, and system events against a CRM entity.
- Display chronological activity history for a lead, contact, company, or deal.
- Activity creation records the acting user and timestamp.
- System-generated events cannot be edited as if they were user notes.

### FR-08 — Tasks and follow-ups

- Create tasks with title, description, due date, priority, assignee, status, and optional CRM entity association.
- Support `open`, `in_progress`, `completed`, and `cancelled` statuses.
- Users can view their tasks; managers can view team tasks.
- Overdue tasks are clearly surfaced.

### FR-09 — CSV import and export

- Import leads from CSV using a preview and column-mapping step.
- Validate required fields and row-level errors before writing.
- Display accepted, rejected, and duplicate counts.
- Export filtered leads and deals to CSV for authorized users.
- MVP import cap: 2,000 rows per upload; larger imports require the background-job release.
- CSV input is treated as untrusted; defend against formula injection on exports.

### FR-10 — Dashboard and analytics

- Display open pipeline value, open deal count, new leads in selected period, deals won/lost, and overdue tasks.
- Display deals by stage, leads by source, and recent activities.
- Provide date-range filters with documented calculation rules.
- Metrics must be generated from database data, not hard-coded illustrations.
- Currency totals must not be mixed across currencies; show separate totals or enforce a workspace default currency for the MVP.

### FR-11 — AI assistance

- A user can request a summary for a lead based only on CRM data they are permitted to access.
- A user can request a follow-up email draft based on lead and recent activity context.
- The UI labels AI results as suggestions and lets the user edit, copy, regenerate, or discard.
- AI does not send email, change deal stages, assign leads, or create external side effects autonomously.
- Store provider, model, generation kind, status, requesting user, and timestamps; do not store unnecessary raw prompts or secrets.
- Handle timeout, rate limit, invalid output, provider unavailability, and token limits gracefully.

### FR-12 — API lead intake and webhooks (V1 after core MVP)

- Workspace admins can create and revoke scoped API keys; only the key prefix is displayed after creation.
- Public lead intake endpoint validates key scope, payload schema, and rate limits.
- Outbound webhooks support event subscriptions, HMAC signatures, retry policy, and delivery history.
- Webhook secrets are shown once and encrypted at rest using a managed secret/encryption mechanism.
- Webhook deliveries are idempotent from the receiver's perspective through event IDs.

### FR-13 — Audit trail

- Record security-sensitive and business-critical changes: member role changes, lead assignment, lead conversion, deal stage/value changes, exports, API key creation/revocation, and integration configuration changes.
- Audit records are append-only to normal application users.
- Do not store passwords, tokens, or full sensitive request bodies in audit records.

## 3. Non-functional requirements

- Security: OWASP API Security Top 10 risks are used as a review checklist, particularly object-level authorization, authentication, resource consumption, function-level authorization, and misconfiguration.
- Tenant isolation: all tenant-owned records are workspace-scoped and have cross-tenant denial tests.
- Reliability: core CRM actions should be transactional; a lead conversion must not leave partial records.
- Performance target for demo: p95 under 500 ms for common list/detail operations with seeded demo data of 10,000 leads and 2,000 deals, excluding external AI calls. This is a test target, not a public SLA.
- Accessibility: keyboard-operable workflows, visible focus, form labels, adequate contrast, and semantic controls; target WCAG 2.2 AA for key flows.
- Maintainability: typed frontend, Pydantic API schemas, migrations, modular services, automated tests, and documented local setup.
- Observability: structured logs with request IDs; metrics for API errors, latency, AI failures, imports, and webhook delivery.
- Privacy: minimize personal data, provide export and deletion workflows as applicable, and disclose AI data handling in product settings/privacy copy.

## 4. Release acceptance criteria

MVP can be called complete only when:

1. An owner can register, create a workspace, and invite team members.
2. A sales rep can create and manage leads, contacts, companies, deals, tasks, and activities.
3. A lead can be converted transactionally into a contact and optionally a company and deal.
4. Dashboard metrics match the underlying records for defined test fixtures.
5. CSV import preview and row validation work within the stated cap.
6. API authorization and RLS tests prove workspace A cannot access workspace B.
7. The AI features return structured suggestions and never send automatically.
8. Tests, deployment, setup docs, and demo walkthrough are complete.

## 5. Product assumptions to validate

- Small agencies prefer a focused CRM over a broad all-in-one suite.
- Human-reviewed AI lead context is useful enough to differentiate the product.
- Lead capture via API/webhook is more useful initially than building native integrations for every CRM/email provider.
- A compact role model is adequate for the first demo.
