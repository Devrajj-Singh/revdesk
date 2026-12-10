# 03 — Personas, Roles, and User Stories

## Personas

### Workspace owner
Owns the workspace, controls billing-ready settings (billing itself is out of scope), manages admins, and can access all workspace CRM data.

### Workspace admin
Configures workspace settings, invites users, manages pipeline stages, and manages integrations when available.

### Sales manager
Oversees team leads and deals, assigns work, monitors pipeline health, and reviews team analytics.

### Sales representative
Works assigned leads and deals, logs interactions, manages personal tasks, and requests AI assistance for records they can access.

## Permission matrix (baseline)

| Capability | Owner | Admin | Manager | Sales rep |
|---|---:|---:|---:|---:|
| Read all workspace CRM records | Yes | Yes | Yes | Assigned/created records by default |
| Create leads, contacts, companies, deals | Yes | Yes | Yes | Yes |
| Edit any lead/deal | Yes | Yes | Yes | Own/assigned records |
| Assign leads to teammates | Yes | Yes | Yes | No |
| Manage workspace members | Yes | Yes | No | No |
| Change member roles | Yes | Yes, except owner | No | No |
| Configure pipeline stages | Yes | Yes | No | No |
| View team analytics | Yes | Yes | Yes | Personal/assigned analytics |
| Manage API keys/webhooks (V1) | Yes | Yes | No | No |
| Delete workspace | Yes | No | No | No |

The owner role is immutable through normal member-management endpoints; ownership transfer is a separate later workflow. Sales rep visibility policy must be enforced by the API query layer, not just hidden in the UI.

## User stories and acceptance criteria

### US-01 — Create workspace
As a new user, I can create a workspace so that my business data is separated from other organizations.

- Workspace slug is unique and normalized.
- Creator receives owner membership in the same transaction/workflow.
- A workspace is not usable until membership is persisted.

### US-02 — Invite teammate
As an owner/admin, I can invite a teammate with a role.

- Invitation email and role are validated.
- Duplicate active invitation is blocked or safely refreshed.
- Invitation expires after a configured period.
- Only owners/admins may invite or change roles.

### US-03 — Capture and qualify lead
As a sales rep, I can create a lead, assign an owner, and update status.

- Name is required; malformed email is rejected.
- Assignment target must be an active member of the same workspace.
- Status transitions are validated and recorded.

### US-04 — Convert lead
As a sales rep, I can convert a qualified lead into a contact and optionally a company and deal.

- Conversion executes in one database transaction.
- A converted lead cannot be converted again.
- Duplicate contact/company candidates are surfaced for review.
- Conversion and related objects are written to the activity/audit trail.

### US-05 — Move deal
As a sales rep, I can move a deal through the pipeline.

- Stage must belong to the active workspace.
- Amount is non-negative and currency is valid.
- Stage change and audit event are atomic.

### US-06 — Plan follow-up
As a sales rep, I can create and complete follow-up tasks.

- Due date, priority, assignee, and status are persisted.
- Assignee must be an active workspace member.
- Overdue state derives from due date and status.

### US-07 — Import leads
As an admin/manager, I can import a CSV after previewing field mappings and validation results.

- Invalid rows are not silently accepted.
- Import result reports created, skipped, duplicate, and rejected counts.
- Import is workspace-scoped and has a 2,000-row MVP cap.

### US-08 — See pipeline health
As a manager, I can view metrics that match the underlying deals and leads.

- Open pipeline excludes won/lost deals.
- Won amount counts only won deals in the date range.
- Currency totals are not incorrectly summed across currencies.

### US-09 — Request AI summary
As a user with access to a lead, I can request a summary of its history.

- Backend checks record access before building AI context.
- Summary indicates it is AI-generated.
- Provider failure does not break CRM functionality.

### US-10 — Draft follow-up
As a user with access to a lead, I can generate and edit a suggested follow-up message.

- Draft is not sent automatically.
- User can copy, regenerate, or discard it.
- AI request is rate-limited and token-bounded.

### US-11 — Prevent cross-tenant access
As a workspace member, I must never see or modify another workspace's records, even if I guess an object ID.

- Cross-tenant detail fetch returns not found or forbidden consistently.
- Cross-tenant update/delete is denied and leaves target data unchanged.
- Automated security tests run for leads, deals, tasks, companies, and activities.
