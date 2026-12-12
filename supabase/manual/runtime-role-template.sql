-- MANUAL TEMPLATE — review in a disposable project and replace the password securely.
-- Do not store the real password in Git. Prefer the dashboard/secret manager for credentials.
-- Run with a privileged migration/admin connection, not the application role.

-- Create a dedicated API runtime role. It must NOT own application tables and must NOT bypass RLS.
create role revdesk_runtime
  login
  password 'REPLACE_WITH_A_LONG_RANDOM_SECRET_OUTSIDE_GIT'
  nosuperuser
  nocreatedb
  nocreaterole
  noinherit
  nobypassrls;

grant connect on database postgres to revdesk_runtime;
grant usage on schema public, private to revdesk_runtime;
grant select, insert, update, delete on all tables in schema public to revdesk_runtime;
grant usage, select on all sequences in schema public to revdesk_runtime;
grant execute on function private.current_workspace_id() to revdesk_runtime;
grant execute on function private.current_user_id() to revdesk_runtime;
grant execute on function private.lookup_invitation_for_acceptance(text) to revdesk_runtime;
grant execute on function private.list_pending_invitations_for_verified_email(text) to revdesk_runtime;
grant execute on function private.lookup_invitation_for_acceptance_by_id(uuid, text) to revdesk_runtime;

-- Set default privileges for future tables created by the migration owner.
-- Replace postgres below if your migration owner is different.
alter default privileges for role postgres in schema public
  grant select, insert, update, delete on tables to revdesk_runtime;
alter default privileges for role postgres in schema public
  grant usage, select on sequences to revdesk_runtime;

-- Verify the role attributes before using it:
-- select rolname, rolsuper, rolbypassrls, rolcreaterole from pg_roles where rolname = 'revdesk_runtime';
-- Expected: rolsuper=false, rolbypassrls=false, rolcreaterole=false.

-- IMPORTANT:
-- A role with direct database access can set transaction-local GUC context. RLS therefore
-- guards against accidental unscoped queries, while FastAPI remains responsible for validating
-- the JWT and active workspace membership before setting app.workspace_id/app.user_id.
-- Never expose this role's password to the browser or to clients.
