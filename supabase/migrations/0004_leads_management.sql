-- RevDesk Milestone M2 (Issue #11) additive Lead Management migration.
-- Apply after 0001_revdesk_schema.sql, 0002_identity_workspace_security.sql,
-- and 0003_pending_invitations_for_verified_email.sql.
-- Preserves all M1 tables, constraints, and fail-closed RLS policies.

-- 1. Extend public.leads with structured name parts, job title, and canonical digits-only phone.
alter table public.leads
  add column if not exists first_name text,
  add column if not exists last_name text,
  add column if not exists job_title text,
  add column if not exists phone_normalized text;

-- Safe backfill for any existing rows created under M0/M1 baseline columns.
update public.leads
set
  first_name = coalesce(
    first_name,
    nullif(split_part(trim(full_name), ' ', 1), '')
  ),
  last_name = coalesce(
    last_name,
    nullif(trim(substring(trim(full_name) from position(' ' in trim(full_name)) + 1)), '')
  )
where (first_name is null or last_name is null)
  and position(' ' in trim(full_name)) > 0;

update public.leads
set first_name = coalesce(first_name, nullif(trim(full_name), ''))
where first_name is null;

-- 2. Integrity checks (non-unique email/phone so different workspaces or duplicate candidates never hard-fail).
do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'ck_leads_full_name_length'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads
      add constraint ck_leads_full_name_length
      check (length(trim(full_name)) between 1 and 200);
  end if;

  if not exists (
    select 1 from pg_constraint
    where conname = 'ck_leads_email_normalized'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads
      add constraint ck_leads_email_normalized
      check (
        email is null
        or (email = lower(trim(email)) and length(email) between 3 and 320)
      );
  end if;

  if not exists (
    select 1 from pg_constraint
    where conname = 'ck_leads_source_allowed'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads
      add constraint ck_leads_source_allowed
      check (
        source in (
          'manual',
          'website',
          'inbound',
          'referral',
          'outbound',
          'event',
          'partner',
          'api',
          'csv_import',
          'other'
        )
      );
  end if;

  if not exists (
    select 1 from pg_constraint
    where conname = 'ck_leads_phone_normalized_digits'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads
      add constraint ck_leads_phone_normalized_digits
      check (phone_normalized is null or phone_normalized ~ '^[0-9]{7,15}$');
  end if;
end $$;

-- 3. Workspace-scoped indexes for filtering, ownership queries, sorting, and duplicate detection.
create index if not exists ix_leads_workspace_phone_norm
  on public.leads(workspace_id, phone_normalized)
  where phone_normalized is not null;

create index if not exists ix_leads_workspace_source_created
  on public.leads(workspace_id, source, created_at desc)
  where archived_at is null;

create index if not exists ix_leads_workspace_created_by
  on public.leads(workspace_id, created_by, created_at desc)
  where archived_at is null;

create index if not exists ix_leads_workspace_active_created
  on public.leads(workspace_id, created_at desc)
  where archived_at is null;

-- 4. Defensive runtime role privilege verification (no ownership, no BYPASSRLS).
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'revdesk_runtime') then
    grant select, insert, update, delete on public.leads to revdesk_runtime;
  end if;
end $$;

-- Reversible down-migration reference (manual rollback only if safe to drop new Lead fields):
-- drop index if exists public.ix_leads_workspace_active_created;
-- drop index if exists public.ix_leads_workspace_created_by;
-- drop index if exists public.ix_leads_workspace_source_created;
-- drop index if exists public.ix_leads_workspace_phone_norm;
-- alter table public.leads
--   drop constraint if exists ck_leads_phone_normalized_digits,
--   drop constraint if exists ck_leads_source_allowed,
--   drop constraint if exists ck_leads_email_normalized,
--   drop constraint if exists ck_leads_full_name_length;
-- alter table public.leads
--   drop column if exists phone_normalized,
--   drop column if exists job_title,
--   drop column if exists last_name,
--   drop column if exists first_name;
