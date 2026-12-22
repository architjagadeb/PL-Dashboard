-- Shortlists for signed-in users (ADR-0006). Run once in the Supabase SQL editor.
-- The browser talks to this table directly, so the rules here are the protection: each user can reach
-- only their own rows, and visitors who are not signed in can reach nothing.

begin;

create table public.shortlist_entries (
  user_id   uuid        not null default auth.uid() references auth.users (id) on delete cascade,
  player_id text        not null check (char_length(player_id) between 1 and 64),
  added_at  timestamptz not null default now(),
  primary key (user_id, player_id)
);

alter table public.shortlist_entries enable row level security;

-- Supabase grants new tables to both roles by default: take that back, then give only what is used.
revoke all on public.shortlist_entries from public, anon, authenticated;
grant select, insert, delete on public.shortlist_entries to authenticated;

create policy "read own"   on public.shortlist_entries for select to authenticated using ((select auth.uid()) = user_id);
create policy "add own"    on public.shortlist_entries for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "remove own" on public.shortlist_entries for delete to authenticated using ((select auth.uid()) = user_id);

-- At most 500 players each, so one account cannot fill the database. The lock makes two saves at the
-- same moment take turns.
create function public.shortlist_limit() returns trigger
language plpgsql set search_path = '' as $$
begin
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(new.user_id::text, 0));
  if (select count(*) from public.shortlist_entries e where e.user_id = new.user_id) >= 500 then
    raise exception 'shortlist_full' using errcode = 'check_violation';
  end if;
  return new;
end $$;

revoke execute on function public.shortlist_limit() from public, anon, authenticated;

create trigger shortlist_limit before insert on public.shortlist_entries
  for each row execute function public.shortlist_limit();

-- Deletes the caller's own account, and with it (on delete cascade) their shortlist. It takes no
-- argument, so nobody else's account can be named.
create function public.delete_own_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = 'insufficient_privilege';
  end if;
  delete from auth.users where id = auth.uid();
end $$;

revoke execute on function public.delete_own_account() from public, anon;
grant execute on function public.delete_own_account() to authenticated;

commit;
