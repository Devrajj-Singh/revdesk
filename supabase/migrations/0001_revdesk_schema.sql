-- RevDesk initial schema baseline.
-- Apply only to a disposable development Supabase project first.
-- Runtime access must use a dedicated least-privilege role that is not the table owner
-- and does not have BYPASSRLS. Migrations should use a separate privileged connection.

create extension if not exists pgcrypto;
create schema if not exists private;

create or replace function private.current_workspace_id()
returns uuid
language sql
stable
as $$
  select nullif(current_setting('app.workspace_id', true), '')::uuid;
$$;

create or replace function private.current_user_id()
returns uuid
language sql
stable
as $$
  select nullif(current_setting('app.user_id', true), '')::uuid;
$$;

revoke all on schema private from public;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.workspaces (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) between 2 and 120),
  slug text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$'),
  default_currency char(3) not null default 'USD',
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.workspace_memberships (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('owner', 'admin', 'manager', 'sales_rep')),
  status text not null default 'active' check (status in ('active', 'suspended')),
  joined_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  unique (workspace_id, user_id),
  unique (workspace_id, id)
);

create unique index if not exists uq_one_owner_per_workspace
  on public.workspace_memberships(workspace_id) where role = 'owner' and status = 'active';

create table if not exists public.workspace_invitations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  email text not null,
  role text not null check (role in ('admin', 'manager', 'sales_rep')),
  invited_by uuid not null references auth.users(id),
  status text not null default 'pending' check (status in ('pending', 'accepted', 'expired', 'revoked')),
  expires_at timestamptz not null,
  accepted_at timestamptz,
  created_at timestamptz not null default now(),
  unique (workspace_id, id)
);

create unique index if not exists uq_pending_workspace_invite
  on public.workspace_invitations(workspace_id, lower(email)) where status = 'pending';

create table if not exists public.pipeline_stages (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  name text not null,
  position integer not null check (position >= 0),
  stage_kind text not null default 'open' check (stage_kind in ('open', 'won', 'lost')),
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  unique (workspace_id, position),
  unique (workspace_id, name)
);

create table if not exists public.companies (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  name text not null,
  domain text,
  website text,
  industry text,
  phone text,
  owner_user_id uuid references auth.users(id),
  created_by uuid not null references auth.users(id),
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, owner_user_id)
    references public.workspace_memberships(workspace_id, user_id)
    deferrable initially deferred
);

-- The composite membership FK above uses (workspace_id, user_id); keep unique key on that pair.
-- This is declared in workspace_memberships; if your Postgres version requires it explicitly,
-- the unique (workspace_id, user_id) constraint above supplies it.

create table if not exists public.contacts (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  company_id uuid,
  full_name text not null,
  email text,
  phone text,
  job_title text,
  owner_user_id uuid references auth.users(id),
  created_by uuid not null references auth.users(id),
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, company_id) references public.companies(workspace_id, id),
  foreign key (workspace_id, owner_user_id)
    references public.workspace_memberships(workspace_id, user_id)
    deferrable initially deferred
);

create table if not exists public.leads (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  full_name text not null,
  email text,
  phone text,
  company_name text,
  source text not null default 'manual',
  status text not null default 'new' check (status in ('new', 'working', 'qualified', 'unqualified', 'converted')),
  notes text,
  assigned_to uuid,
  created_by uuid not null references auth.users(id),
  converted_contact_id uuid,
  converted_at timestamptz,
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, assigned_to)
    references public.workspace_memberships(workspace_id, user_id)
    deferrable initially deferred,
  check ((status = 'converted' and converted_at is not null) or (status <> 'converted' and converted_at is null))
);

create table if not exists public.deals (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  name text not null,
  company_id uuid,
  primary_contact_id uuid,
  pipeline_stage_id uuid not null,
  amount numeric(14,2) not null default 0 check (amount >= 0),
  currency char(3) not null default 'USD',
  expected_close_date date,
  owner_user_id uuid,
  created_by uuid not null references auth.users(id),
  closed_at timestamptz,
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, company_id) references public.companies(workspace_id, id),
  foreign key (workspace_id, primary_contact_id) references public.contacts(workspace_id, id),
  foreign key (workspace_id, pipeline_stage_id) references public.pipeline_stages(workspace_id, id),
  foreign key (workspace_id, owner_user_id)
    references public.workspace_memberships(workspace_id, user_id)
    deferrable initially deferred
);

alter table public.leads
  add constraint fk_lead_converted_contact
  foreign key (workspace_id, converted_contact_id)
  references public.contacts(workspace_id, id)
  deferrable initially deferred;

create table if not exists public.tasks (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  title text not null,
  description text,
  due_at timestamptz,
  priority text not null default 'normal' check (priority in ('low', 'normal', 'high', 'urgent')),
  status text not null default 'open' check (status in ('open', 'in_progress', 'completed', 'cancelled')),
  assigned_to uuid,
  created_by uuid not null references auth.users(id),
  lead_id uuid,
  contact_id uuid,
  company_id uuid,
  deal_id uuid,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, assigned_to)
    references public.workspace_memberships(workspace_id, user_id)
    deferrable initially deferred,
  foreign key (workspace_id, lead_id) references public.leads(workspace_id, id),
  foreign key (workspace_id, contact_id) references public.contacts(workspace_id, id),
  foreign key (workspace_id, company_id) references public.companies(workspace_id, id),
  foreign key (workspace_id, deal_id) references public.deals(workspace_id, id),
  check (num_nonnulls(lead_id, contact_id, company_id, deal_id) <= 1)
);

create table if not exists public.activities (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  activity_type text not null check (activity_type in ('note', 'call', 'meeting', 'email', 'status_change', 'stage_change', 'lead_converted', 'task_completed')),
  subject text,
  body text,
  occurred_at timestamptz not null default now(),
  actor_user_id uuid references auth.users(id),
  lead_id uuid,
  contact_id uuid,
  company_id uuid,
  deal_id uuid,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, lead_id) references public.leads(workspace_id, id),
  foreign key (workspace_id, contact_id) references public.contacts(workspace_id, id),
  foreign key (workspace_id, company_id) references public.companies(workspace_id, id),
  foreign key (workspace_id, deal_id) references public.deals(workspace_id, id),
  check (num_nonnulls(lead_id, contact_id, company_id, deal_id) = 1)
);

create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  action text not null,
  entity_type text not null,
  entity_id uuid,
  before_state jsonb,
  after_state jsonb,
  request_id text,
  created_at timestamptz not null default now(),
  unique (workspace_id, id)
);

create table if not exists public.ai_generations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  actor_user_id uuid not null references auth.users(id),
  lead_id uuid,
  generation_kind text not null check (generation_kind in ('lead_summary', 'follow_up_draft')),
  provider text not null,
  model text not null,
  status text not null check (status in ('succeeded', 'failed')),
  output jsonb,
  input_fingerprint text,
  latency_ms integer,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, lead_id) references public.leads(workspace_id, id)
);

-- Indexes for common workspace-scoped access patterns.
create index if not exists ix_leads_workspace_status_created on public.leads(workspace_id, status, created_at desc) where archived_at is null;
create index if not exists ix_leads_workspace_assignee on public.leads(workspace_id, assigned_to, status) where archived_at is null;
create index if not exists ix_leads_workspace_email on public.leads(workspace_id, lower(email)) where email is not null;
create index if not exists ix_contacts_workspace_created on public.contacts(workspace_id, created_at desc) where archived_at is null;
create index if not exists ix_contacts_workspace_email on public.contacts(workspace_id, lower(email)) where email is not null;
create index if not exists ix_companies_workspace_name on public.companies(workspace_id, name) where archived_at is null;
create index if not exists ix_deals_workspace_stage on public.deals(workspace_id, pipeline_stage_id, created_at desc) where archived_at is null;
create index if not exists ix_tasks_workspace_assignee_due on public.tasks(workspace_id, assigned_to, status, due_at);
create index if not exists ix_activities_workspace_lead_time on public.activities(workspace_id, lead_id, occurred_at desc) where lead_id is not null;
create index if not exists ix_activities_workspace_deal_time on public.activities(workspace_id, deal_id, occurred_at desc) where deal_id is not null;
create index if not exists ix_audit_workspace_created on public.audit_logs(workspace_id, created_at desc);

-- Tenant-owned tables: RLS defaults to deny without a transaction-local workspace context.
-- The backend sets context only after JWT verification and active membership validation.
do $$
declare
  tbl text;
begin
  foreach tbl in array array[
    'workspace_memberships', 'workspace_invitations', 'pipeline_stages',
    'companies', 'contacts', 'leads', 'deals', 'tasks', 'activities', 'audit_logs', 'ai_generations'
  ] loop
    execute format('alter table public.%I enable row level security', tbl);
    execute format('alter table public.%I force row level security', tbl);
    execute format('revoke all on table public.%I from anon, authenticated', tbl);
    execute format(
      'create policy tenant_workspace_isolation on public.%I using (workspace_id = private.current_workspace_id()) with check (workspace_id = private.current_workspace_id())',
      tbl
    );
  end loop;
end $$;

-- Workspaces use their primary key as the tenant discriminator. During workspace creation,
-- the API generates the UUID, sets transaction-local context, then inserts the workspace
-- and owner membership in the same transaction.
alter table public.workspaces enable row level security;
alter table public.workspaces force row level security;
revoke all on table public.workspaces from anon, authenticated;
create policy tenant_workspace_isolation on public.workspaces
  using (id = private.current_workspace_id())
  with check (id = private.current_workspace_id());

alter table public.profiles enable row level security;
alter table public.profiles force row level security;
revoke all on table public.profiles from anon, authenticated;
create policy profile_self_access on public.profiles
  using (id = private.current_user_id())
  with check (id = private.current_user_id());

-- Required manual environment step:
-- 1. Create a dedicated runtime DB role that is not a superuser, table owner, or BYPASSRLS.
-- 2. Grant only required schema/table/sequence privileges to that role.
-- 3. Grant USAGE on schema private and EXECUTE on private.current_workspace_id/current_user_id.
-- 4. Set transaction-local context on every request after checking membership:
--    SELECT set_config('app.workspace_id', :workspace_id, true);
--    SELECT set_config('app.user_id', :user_id, true);
-- 5. Keep migration credentials separate from runtime credentials.
-- 6. Add pgTAP or equivalent tests for RLS allow/deny behavior before application data use.
