-- Proves the shortlist rules with two made-up users. Run in the Supabase SQL editor after the migration.
-- Everything is undone at the end (rollback). Success: the last result says "all rules hold".
-- Any broken rule stops it with an error that names the rule.

begin;

insert into auth.users (id, email) values
  ('00000000-0000-4000-8000-00000000000a', 'a@check.invalid'),
  ('00000000-0000-4000-8000-00000000000b', 'b@check.invalid');

-- User A saves two players.
select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-00000000000a","role":"authenticated"}', true),
       set_config('request.jwt.claim.sub', '00000000-0000-4000-8000-00000000000a', true);
set local role authenticated;
insert into public.shortlist_entries (player_id) values ('1'), ('2');

-- User B sees, removes and forges nothing of A's.
select set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-00000000000b","role":"authenticated"}', true),
       set_config('request.jwt.claim.sub', '00000000-0000-4000-8000-00000000000b', true);
do $$ declare n int; begin
  select count(*) into n from public.shortlist_entries;
  if n <> 0 then raise exception 'BROKEN: a user can read another user''s shortlist'; end if;
  delete from public.shortlist_entries;
  get diagnostics n = row_count;
  if n <> 0 then raise exception 'BROKEN: a user can remove another user''s players'; end if;
  begin
    insert into public.shortlist_entries (user_id, player_id) values ('00000000-0000-4000-8000-00000000000a', '3');
    raise exception 'BROKEN: a user can add to another user''s shortlist';
  exception when insufficient_privilege then null; end;
  begin
    update public.shortlist_entries set player_id = '9';
    raise exception 'BROKEN: rows can be changed';
  exception when insufficient_privilege then null; end;
  -- The limit: 500 fit, one more does not.
  insert into public.shortlist_entries (player_id) select g::text from generate_series(1, 500) g;
  begin
    insert into public.shortlist_entries (player_id) values ('501');
    raise exception 'BROKEN: the 500 limit does not hold';
  exception when check_violation then null; end;
end $$;

-- B deletes their own account: B and B's list go, A stays.
select public.delete_own_account();
reset role;
do $$ begin
  if exists (select 1 from auth.users where id = '00000000-0000-4000-8000-00000000000b')
     or exists (select 1 from public.shortlist_entries where user_id = '00000000-0000-4000-8000-00000000000b')
    then raise exception 'BROKEN: deleting an account leaves something behind'; end if;
  if (select count(*) from public.shortlist_entries where user_id = '00000000-0000-4000-8000-00000000000a') <> 2
    then raise exception 'BROKEN: another user''s shortlist changed'; end if;
end $$;

-- A visitor who is not signed in reaches nothing.
select set_config('request.jwt.claims', '', true), set_config('request.jwt.claim.sub', '', true);
set local role anon;
do $$ begin
  begin
    perform 1 from public.shortlist_entries;
    raise exception 'BROKEN: a signed-out visitor can read shortlists';
  exception when insufficient_privilege then null; end;
  begin
    perform public.delete_own_account();
    raise exception 'BROKEN: a signed-out visitor can call the deletion';
  exception when insufficient_privilege then null; end;
end $$;
reset role;

select 'all rules hold' as result;
rollback;
