-- RevDesk Milestone M1 additive migration for verified-email invitation discovery and acceptance.
-- Apply after 0001_revdesk_schema.sql and 0002_identity_workspace_security.sql.
-- Does not modify 0001_revdesk_schema.sql or 0002_identity_workspace_security.sql.

-- 1. Restricted SECURITY DEFINER helper listing pending, non-expired invitations for a
-- server-verified email address (never exposes token_hash or other users' invitations).
create or replace function private.list_pending_invitations_for_verified_email(p_email text)
returns table (
  id uuid,
  workspace_id uuid,
  workspace_name text,
  workspace_slug text,
  email text,
  role text,
  expires_at timestamptz,
  created_at timestamptz
)
language sql
stable
security definer
set search_path = pg_catalog, public
as $$
  select
    wi.id,
    wi.workspace_id,
    w.name as workspace_name,
    w.slug as workspace_slug,
    lower(wi.email) as email,
    wi.role,
    wi.expires_at,
    wi.created_at
  from public.workspace_invitations wi
  join public.workspaces w
    on w.id = wi.workspace_id
  where p_email is not null
    and length(trim(p_email)) >= 3
    and wi.status = 'pending'
    and wi.expires_at > now()
    and lower(wi.email) = lower(trim(p_email))
  order by wi.created_at desc;
$$;

revoke all on function private.list_pending_invitations_for_verified_email(text) from public;
revoke all on function private.list_pending_invitations_for_verified_email(text) from anon, authenticated;

-- 2. Restricted SECURITY DEFINER helper resolving an invitation by ID only when its normalized
-- email matches the server-verified caller email (prevents cross-user invitation ID probing).
create or replace function private.lookup_invitation_for_acceptance_by_id(
  p_invitation_id uuid,
  p_email text
)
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
  where p_invitation_id is not null
    and p_email is not null
    and length(trim(p_email)) >= 3
    and wi.id = p_invitation_id
    and lower(wi.email) = lower(trim(p_email))
  limit 1;
$$;

revoke all on function private.lookup_invitation_for_acceptance_by_id(uuid, text) from public;
revoke all on function private.lookup_invitation_for_acceptance_by_id(uuid, text) from anon, authenticated;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'revdesk_runtime') then
    grant execute on function private.list_pending_invitations_for_verified_email(text) to revdesk_runtime;
    grant execute on function private.lookup_invitation_for_acceptance_by_id(uuid, text) to revdesk_runtime;
  end if;
end $$;
