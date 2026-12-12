"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { DuplicateCandidatesAlert } from "@/features/leads/duplicate-candidates-alert";
import { LEAD_SOURCE_OPTIONS, LEAD_STATUS_OPTIONS } from "@/features/leads/lead-constants";
import { ApiClientError, checkLeadDuplicates } from "@/lib/api-client";
import type { LeadDuplicateCandidate, LeadRecord, LeadSource, LeadStatus } from "@/types/leads";
import type { WorkspaceMember } from "@/types/workspaces";

const leadFormSchema = z
  .object({
    first_name: z.string().trim().max(100, "First name must be 100 characters or fewer"),
    last_name: z.string().trim().max(100, "Last name must be 100 characters or fewer"),
    email: z
      .string()
      .trim()
      .refine((val) => val === "" || z.string().email().safeParse(val).success, {
        message: "Enter a valid email address",
      }),
    phone: z
      .string()
      .trim()
      .max(40, "Phone must be 40 characters or fewer")
      .refine(
        (val) => {
          if (val === "") return true;
          const digits = val.replace(/\D+/g, "");
          return digits.length >= 7 && digits.length <= 15;
        },
        { message: "Phone must contain between 7 and 15 digits" },
      ),
    company_name: z.string().trim().max(160, "Company name must be 160 characters or fewer"),
    job_title: z.string().trim().max(120, "Job title must be 120 characters or fewer"),
    source: z.enum([
      "manual",
      "website",
      "inbound",
      "referral",
      "outbound",
      "event",
      "partner",
      "api",
      "csv_import",
      "other",
    ]),
    status: z.enum(["new", "working", "qualified", "unqualified", "converted"]),
    assigned_to: z.string(),
    notes: z.string().trim().max(4000, "Notes must be 4000 characters or fewer"),
  })
  .refine((data) => data.first_name.length > 0 || data.last_name.length > 0, {
    message: "First name is required",
    path: ["first_name"],
  });

export type LeadFormValues = z.infer<typeof leadFormSchema>;

export function LeadForm({
  workspaceId,
  accessToken,
  currentUserId,
  canAssign,
  showAssigneeField,
  members,
  initialLead,
  isSubmitting,
  serverError,
  submitLabel,
  onSubmitValues,
  onCancel,
}: {
  workspaceId: string;
  accessToken: string;
  currentUserId: string;
  canAssign: boolean;
  showAssigneeField?: boolean;
  members: WorkspaceMember[];
  initialLead?: LeadRecord;
  isSubmitting: boolean;
  serverError: ApiClientError | string | null;
  submitLabel: string;
  onSubmitValues: (values: {
    first_name: string | null;
    last_name: string | null;
    email: string | null;
    phone: string | null;
    company_name: string | null;
    job_title: string | null;
    source: LeadSource;
    status: LeadStatus;
    assigned_to?: string | null;
    notes: string | null;
  }) => void;
  onCancel?: () => void;
}) {
  const [preflightDuplicates, setPreflightDuplicates] = useState<LeadDuplicateCandidate[]>([]);

  const isEdit = Boolean(initialLead);
  const isArchived = Boolean(initialLead?.archived_at);
  const isConverted = initialLead?.status === "converted";
  const allowAssigneeInput = (showAssigneeField ?? !isEdit) && canAssign;

  const {
    register,
    handleSubmit,
    getValues,
    formState: { errors },
  } = useForm<LeadFormValues>({
    resolver: zodResolver(leadFormSchema),
    defaultValues: {
      first_name: initialLead?.first_name ?? initialLead?.full_name ?? "",
      last_name: initialLead?.last_name ?? "",
      email: initialLead?.email ?? "",
      phone: initialLead?.phone ?? "",
      company_name: initialLead?.company_name ?? "",
      job_title: initialLead?.job_title ?? "",
      source: initialLead?.source ?? "manual",
      status: initialLead?.status ?? "new",
      assigned_to: initialLead ? (initialLead.assigned_to ?? "") : currentUserId,
      notes: initialLead?.notes ?? "",
    },
  });

  const activeMembers = members.filter((member) => member.status === "active");

  const runDuplicatePreflight = async () => {
    const email = getValues("email").trim();
    const phone = getValues("phone").trim();
    if (!email && !phone) {
      setPreflightDuplicates([]);
      return;
    }
    try {
      const matches = await checkLeadDuplicates(accessToken, workspaceId, {
        email: email || null,
        phone: phone || null,
        exclude_lead_id: initialLead?.id ?? null,
      });
      setPreflightDuplicates(matches);
    } catch {
      // Preflight is advisory; server create/update remains authoritative.
    }
  };

  const apiErrorMessage = serverError instanceof ApiClientError ? serverError.message : serverError;
  const apiErrorDetails = serverError instanceof ApiClientError ? serverError.details : [];

  const availableStatuses = LEAD_STATUS_OPTIONS.filter((opt) =>
    isConverted ? opt.value === "converted" : opt.value !== "converted",
  );

  const handleFormSubmit = (values: LeadFormValues) => {
    onSubmitValues({
      first_name: values.first_name || null,
      last_name: values.last_name || null,
      email: values.email ? values.email.toLowerCase() : null,
      phone: values.phone || null,
      company_name: values.company_name || null,
      job_title: values.job_title || null,
      source: values.source,
      status: values.status,
      ...(allowAssigneeInput ? { assigned_to: values.assigned_to || null } : {}),
      notes: values.notes || null,
    });
  };

  return (
    <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-4" noValidate>
      {apiErrorMessage ? (
        <div
          role="alert"
          className="space-y-1 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
        >
          <p className="font-medium">{apiErrorMessage}</p>
          {apiErrorDetails.length > 0 ? (
            <ul className="list-disc space-y-0.5 pl-4">
              {apiErrorDetails.map((detail, idx) => (
                <li key={`${detail.field ?? "field"}-${idx}`}>
                  {detail.field ? `${detail.field}: ` : ""}
                  {detail.message}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      <DuplicateCandidatesAlert
        candidates={preflightDuplicates}
        workspaceId={workspaceId}
        title="Possible duplicate lead detected"
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="lead-first-name">First name *</Label>
          <Input
            id="lead-first-name"
            placeholder="Taylor"
            disabled={isArchived}
            aria-invalid={Boolean(errors.first_name)}
            {...register("first_name")}
          />
          {errors.first_name ? (
            <p className="text-xs text-red-700">{errors.first_name.message}</p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-last-name">Last name</Label>
          <Input
            id="lead-last-name"
            placeholder="Morgan"
            disabled={isArchived}
            aria-invalid={Boolean(errors.last_name)}
            {...register("last_name")}
          />
          {errors.last_name ? (
            <p className="text-xs text-red-700">{errors.last_name.message}</p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-email">Email</Label>
          <Input
            id="lead-email"
            type="email"
            placeholder="taylor@northstar.example"
            disabled={isArchived}
            aria-invalid={Boolean(errors.email)}
            {...register("email", {
              onBlur: () => void runDuplicatePreflight(),
            })}
          />
          {errors.email ? <p className="text-xs text-red-700">{errors.email.message}</p> : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-phone">Phone</Label>
          <Input
            id="lead-phone"
            type="tel"
            placeholder="+1 (555) 234-5678"
            disabled={isArchived}
            aria-invalid={Boolean(errors.phone)}
            {...register("phone", {
              onBlur: () => void runDuplicatePreflight(),
            })}
          />
          {errors.phone ? <p className="text-xs text-red-700">{errors.phone.message}</p> : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-company">Company name</Label>
          <Input
            id="lead-company"
            placeholder="Northstar Studio"
            disabled={isArchived}
            aria-invalid={Boolean(errors.company_name)}
            {...register("company_name")}
          />
          {errors.company_name ? (
            <p className="text-xs text-red-700">{errors.company_name.message}</p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-job-title">Job title</Label>
          <Input
            id="lead-job-title"
            placeholder="VP of Operations"
            disabled={isArchived}
            aria-invalid={Boolean(errors.job_title)}
            {...register("job_title")}
          />
          {errors.job_title ? (
            <p className="text-xs text-red-700">{errors.job_title.message}</p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-source">Source</Label>
          <Select id="lead-source" disabled={isArchived} {...register("source")}>
            {LEAD_SOURCE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="lead-status">Status</Label>
          <Select id="lead-status" disabled={isArchived || isConverted} {...register("status")}>
            {availableStatuses.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
          {isEdit && !isConverted ? (
            <p className="text-[11px] text-muted-foreground">
              Validated transitions apply; converted status is reserved for lead conversion.
            </p>
          ) : null}
        </div>
      </div>

      {allowAssigneeInput ? (
        <div className="space-y-1.5">
          <Label htmlFor="lead-assignee">Assigned owner</Label>
          <Select
            id="lead-assignee"
            disabled={isArchived || isSubmitting}
            {...register("assigned_to")}
          >
            <option value="">Unassigned</option>
            {activeMembers.map((member) => (
              <option key={member.user_id} value={member.user_id}>
                {member.display_name || member.user_id} ({member.role})
              </option>
            ))}
          </Select>
        </div>
      ) : null}

      <div className="space-y-1.5">
        <Label htmlFor="lead-notes">Notes</Label>
        <textarea
          id="lead-notes"
          rows={3}
          disabled={isArchived}
          placeholder="Qualification context, discovery call notes, or next steps..."
          className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50"
          {...register("notes")}
        />
        {errors.notes ? <p className="text-xs text-red-700">{errors.notes.message}</p> : null}
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
        {onCancel ? (
          <Button type="button" variant="outline" onClick={onCancel}>
            Cancel
          </Button>
        ) : null}
        <Button type="submit" disabled={isSubmitting || isArchived}>
          {isSubmitting ? "Saving..." : submitLabel}
        </Button>
      </div>
    </form>
  );
}
