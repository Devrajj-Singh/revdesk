-- RevDesk Milestone M1 additive security & invitation migration.
-- Apply after 0001_revdesk_schema.sql. Does not modify 0001_revdesk_schema.sql.

-- 1. Invitation token hashing, acceptance attribution, and lifecycle timestamps.
alter table public.workspace_invitations
  add column if not exists token_hash text,
  add column if not exists accepted_by uuid references auth.users(id),
  add column if not exists revoked_at timestamptz,
  add column if not exists updated_at timestamptz not null default now();

create unique index if not exists uq_workspace_invitations_token_hash
  on public.workspace_invitations(token_hash)
  where token_hash is not null;

create index if not exists ix_workspace_invitations_workspace_status
  on public.workspace_invitations(workspace_id, status, expires_at);

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'ck_workspace_invitations_email_normalized'
      and conrelid = 'public.workspace_invitations'::regclass
  ) then
    alter table public.workspace_invitations
      add constraint ck_workspace_invitations_email_normalized
      check (email = lower(trim(email)) and length(email) >= 3);
  end if;
end $$;

-- 2. Membership and workspace bootstrap policies when no workspace is selected yet.
-- Notice `private.current_workspace_id() is null` ensures that once a transaction enters
-- a workspace-scoped context (app.workspace_id set), tenant queries remain strictly confined
-- to that single workspace and cannot accidentally read memberships from other workspaces.
create policy membership_self_select on public.workspace_memberships
  for select
  using (
    private.current_workspace_id() is null
    and private.current_user_id() is not null
    and user_id = private.current_user_id()
  );

create policy workspace_member_select on public.workspaces
  for select
  using (
    private.current_workspace_id() is null
    and private.current_user_id() is not null
    and exists (
      select 1
      from public.workspace_memberships m
      where m.workspace_id = workspaces.id
        and m.user_id = private.current_user_id()
        and m.status = 'active'
    )
  );

-- 3. Restrictive member profile visibility: active members of the selected workspace
-- may read co-member profiles (display_name, avatar_url) only within that workspace.
create policy profile_workspace_member_select on public.profiles
  for select
  using (
    private.current_workspace_id() is not null
    and private.current_user_id() is not null
    and exists (
      select 1
      from public.workspace_memberships caller
      where caller.workspace_id = private.current_workspace_id()
        and caller.user_id = private.current_user_id()
        and caller.status = 'active'
    )
    and exists (
      select 1
      from public.workspace_memberships target
      where target.workspace_id = private.current_workspace_id()
        and target.user_id = profiles.id
    )
  );

-- 4. Minimal SECURITY DEFINER helper to resolve an invitation's workspace and state
-- by SHA-256 token hash before the caller is a member of that workspace.
-- FastAPI still validates email verification, expiry, and membership inside the
-- subsequent workspace-scoped transaction with FOR UPDATE row locking.
create or replace function private.lookup_invitation_for_acceptance(p_token_hash text)
returns table (
  id uuid,
  workspace_id uuid,
  email text,
  role text,
  status text,
  expires_at timestamptz
)
language sql
stable
security definer
set search_path = pg_catalog, public
as $$
  select
    wi.id,
    wi.workspace_id,
    lower(wi.email) as email,
    wi.role,
    wi.status,
    wi.expires_at
  from public.workspace_invitations wi
  where p_token_hash is not null
    and length(p_token_hash) = 64
    and wi.token_hash = p_token_hash
  limit 1;
$$;

revoke all on function private.lookup_invitation_for_acceptance(text) from public;
revoke all on function private.lookup_invitation_for_acceptance(text) from anon, authenticated;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'revdesk_runtime') then
    grant execute on function private.lookup_invitation_for_acceptance(text) to revdesk_runtime;
  end if;
end $$;
