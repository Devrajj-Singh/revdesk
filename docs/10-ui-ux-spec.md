# 10 — UI/UX Specification

## Visual direction

Professional, calm B2B SaaS. Prioritize information density and clear hierarchy over decorative gradients. Build a consistent light theme first; add dark theme only after core flows are stable.

## Application shell

- Left sidebar: Overview, Leads, Contacts, Companies, Deals, Tasks, Reports, Integrations (V1), Settings.
- Top bar: workspace switcher, global search, notifications placeholder, help, profile menu.
- Main area: page title, contextual description, primary action, filters, content.
- Responsive: sidebar collapses on small screens; core record views remain usable on tablet/mobile.

## Key screens

1. Public marketing/landing page with product explanation and demo CTA.
2. Sign in, sign up, email verification and password reset.
3. Workspace creation and invitation acceptance.
4. Overview dashboard.
5. Leads list, create/edit drawer or page, lead detail with activity timeline.
6. Contacts list and detail.
7. Companies list and detail.
8. Deals pipeline Kanban and table view.
9. Task list/calendar-style due view.
10. CSV import wizard: upload, map columns, preview, validate, confirm, results.
11. AI side panel on lead detail with summary and draft actions (V1).
12. Workspace/team/settings pages.

## Design system

- Use a consistent spacing scale, typographic scale, color tokens, radius, shadows, and focus ring.
- Use semantic status colors: neutral for new/open, blue for in progress, green for won/completed, red for lost/overdue/error, amber for needs attention.
- All tables need loading skeleton, empty state, error state, pagination, and responsive behavior.
- Destructive actions require confirmation and clear consequences.
- Forms provide inline validation and server error mapping.
- Buttons and controls must have accessible labels; do not communicate status by color alone.

## Dashboard cards

- Open pipeline value (one currency at a time or separated by currency).
- Active deals.
- New leads this period.
- Deals won this period.
- Overdue follow-ups.
- Pipeline by stage.
- Leads by source.
- Recent activity.

Do not show impressive-looking but fabricated data in the actual working demo. Use generated seed data, and mark it as sample/demo.
