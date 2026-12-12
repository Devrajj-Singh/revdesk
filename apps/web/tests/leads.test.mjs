import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import {
  LEAD_SOURCE_OPTIONS,
  LEAD_STATUS_OPTIONS,
  leadSourceLabel,
  leadStatusBadgeVariant,
  leadStatusLabel,
} from "../src/features/leads/lead-constants.ts";
import { buildLeadsQueryString } from "../src/lib/api-client/leads-query.ts";

test("buildLeadsQueryString serializes filters, date bounds, sorting, and pagination", () => {
  assert.equal(buildLeadsQueryString(), "");
  assert.equal(buildLeadsQueryString({ search: "   " }), "");

  const qs = buildLeadsQueryString({
    search: "  acme corp ",
    status: "qualified",
    source: "inbound",
    assigned_to: "user-123",
    unassigned: true,
    created_from: "2026-12-01",
    created_to: "2026-12-10",
    include_archived: true,
    sort_by: "company_name",
    sort_dir: "asc",
    page: 2,
    page_size: 25,
  });

  const parsed = new URLSearchParams(qs);
  assert.equal(parsed.get("search"), "acme corp");
  assert.equal(parsed.get("status"), "qualified");
  assert.equal(parsed.get("source"), "inbound");
  assert.equal(parsed.get("unassigned"), "true");
  assert.equal(parsed.get("assigned_to"), null);
  assert.equal(parsed.get("created_from"), "2026-12-01T00:00:00Z");
  assert.equal(parsed.get("created_to"), "2026-12-10T23:59:59Z");
  assert.equal(parsed.get("include_archived"), "true");
  assert.equal(parsed.get("sort_by"), "company_name");
  assert.equal(parsed.get("sort_dir"), "asc");
  assert.equal(parsed.get("page"), "2");
  assert.equal(parsed.get("page_size"), "25");
});

test("buildLeadsQueryString preserves assigned_to when unassigned filter is false", () => {
  const qs = buildLeadsQueryString({
    assigned_to: "rep-456",
    unassigned: false,
    page: 1,
  });
  const parsed = new URLSearchParams(qs);
  assert.equal(parsed.get("assigned_to"), "rep-456");
  assert.equal(parsed.get("unassigned"), null);
});

test("lead constants provide labels and status badge variants", () => {
  assert.deepEqual(
    LEAD_STATUS_OPTIONS.map((item) => item.value),
    ["new", "working", "qualified", "unqualified", "converted"],
  );
  assert.ok(LEAD_SOURCE_OPTIONS.some((item) => item.value === "manual"));
  assert.equal(leadStatusLabel("working"), "Working");
  assert.equal(leadSourceLabel("csv_import"), "CSV Import");
  assert.equal(leadStatusBadgeVariant("new"), "neutral");
  assert.equal(leadStatusBadgeVariant("working"), "info");
  assert.equal(leadStatusBadgeVariant("qualified"), "success");
  assert.equal(leadStatusBadgeVariant("unqualified"), "warning");
});

test("lead pages and components implement required flows, consolidated actions, and error handling without M2 mock data", () => {
  const listPagePath = path.resolve("src/app/workspaces/[workspaceId]/leads/page.tsx");
  const detailPagePath = path.resolve("src/app/workspaces/[workspaceId]/leads/[leadId]/page.tsx");
  const formPath = path.resolve("src/features/leads/lead-form.tsx");
  const bannerPath = path.resolve("src/features/leads/lead-feedback-banner.tsx");
  const dupAlertPath = path.resolve("src/features/leads/duplicate-candidates-alert.tsx");
  const apiClientPath = path.resolve("src/lib/api-client/leads.ts");

  const listSource = fs.readFileSync(listPagePath, "utf8");
  const detailSource = fs.readFileSync(detailPagePath, "utf8");
  const formSource = fs.readFileSync(formPath, "utf8");
  const bannerSource = fs.readFileSync(bannerPath, "utf8");
  const dupSource = fs.readFileSync(dupAlertPath, "utf8");
  const clientSource = fs.readFileSync(apiClientPath, "utf8");

  // List page retains create, search/filters, include archived, feedback, duplicates, and single View action.
  assert.match(listSource, /fetchLeads/);
  assert.match(listSource, /createLead/);
  assert.match(listSource, /includeArchived/);
  assert.match(listSource, /Include archived leads/);
  assert.match(listSource, /ApiClientError/);
  assert.match(listSource, /LeadFeedbackBanner/);
  assert.match(listSource, /DuplicateCandidatesAlert/);
  assert.doesNotMatch(listSource, /archiveLead/);
  assert.doesNotMatch(listSource, /confirmArchiveId/);

  // Detail page defaults to read-only, uses explicit Edit Lead / Save Changes / Cancel, and single Owner Assignment + Archive.
  assert.match(detailSource, /useState\(false\)/);
  assert.match(detailSource, /Edit Lead/);
  assert.match(detailSource, /submitLabel="Save Changes"/);
  assert.match(detailSource, /onCancel=\{\(\) =>/);
  assert.match(detailSource, /showAssigneeField=\{false\}/);
  assert.match(detailSource, /Owner Assignment/);
  assert.match(detailSource, /fetchLeadDetail/);
  assert.match(detailSource, /updateLead/);
  assert.match(detailSource, /assignLead/);
  assert.match(detailSource, /archiveLead/);
  assert.match(detailSource, /Confirm archive/);
  assert.match(detailSource, /LeadFeedbackBanner/);
  assert.match(detailSource, /DuplicateCandidatesAlert/);
  assert.match(detailSource, /key=\{`\$\{params\.workspaceId\}:\$\{params\.leadId\}`\}/);

  // Form disables duplicate assignee input in edit mode and preserves duplicate preflight.
  assert.match(formSource, /showAssigneeField \?\? !isEdit/);
  assert.match(formSource, /checkLeadDuplicates/);
  assert.match(formSource, /role="alert"/);

  // Notification banner is transient and dismissible.
  assert.match(bannerSource, /autoHideMs/);
  assert.match(bannerSource, /setTimeout/);
  assert.match(bannerSource, /Dismiss notification/);
  assert.match(bannerSource, /role="status"/);

  assert.match(dupSource, /Potential duplicate lead/);

  assert.match(clientSource, /\/api\/v1\/workspaces\/\$\{workspaceId\}\/leads/);
  assert.match(clientSource, /\/duplicate-check/);
  assert.match(clientSource, /\/assign/);
  assert.match(clientSource, /\/archive/);
});
