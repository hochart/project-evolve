-- Run once in Supabase: SQL Editor, New query, paste, Run.
-- Supabase keeps the accounts itself. This only lets a signed-in person delete their own.
create or replace function public.delete_my_account()
returns void
language sql
security definer
set search_path = ''
as $$
  delete from auth.users where id = (select auth.uid());
$$;

revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
