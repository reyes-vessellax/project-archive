-- DigMart beta backend: accounts, one-time invite codes, devices and bug/crash reports.
-- Runs on a Supabase project (Postgres + Supabase Auth + Storage). Apply it once in the SQL editor or with
-- `supabase db push`. Safe to run again: everything is "if not exists" / "or replace".
--
-- Who can do what:
--   anon (the app before sign-in) ....... may ask whether an invite code is usable. Nothing else.
--   authenticated (a signed-in user) .... reads and edits their own profile, registers their own devices,
--                                         files their own reports. Never sees anyone else's rows.
--   service_role (the admin tool only) .. everything. That key is never put in the app.

-- ------------------------------------------------------------------ invite codes
-- Codes are stored as capitals and digits only; people may type them in any case, with dashes or spaces.
create or replace function public.clean_invite(code text) returns text
language sql immutable as $$ select upper(regexp_replace(coalesce(code, ''), '[^A-Za-z0-9]', '', 'g')) $$;

create table if not exists public.invite_codes (
    code        text primary key check (code = public.clean_invite(code) and length(code) between 8 and 40),
    note        text not null default '',              -- who it was made for ("Marco, Houston")
    created_at  timestamptz not null default now(),
    expires_at  timestamptz,                            -- null = never
    used_by     uuid references auth.users (id) on delete set null,
    used_email  text,                                   -- kept even if the user is later deleted
    used_at     timestamptz
);
alter table public.invite_codes enable row level security;      -- no policies: only service_role reads or writes


-- The sign-up form asks this before sending the password, to give a clear message.
create or replace function public.check_invite(code text) returns boolean
language sql stable security definer set search_path = public as $$
    select exists (select 1 from public.invite_codes i
                   where i.code = public.clean_invite(check_invite.code)
                     and i.used_at is null and (i.expires_at is null or i.expires_at > now()));
$$;
revoke all on function public.check_invite(text) from public;
grant execute on function public.check_invite(text) to anon, authenticated;

-- ------------------------------------------------------------------ profiles
create table if not exists public.profiles (
    id           uuid primary key references auth.users (id) on delete cascade,
    email        text not null,
    name         text not null default '',
    dj_name      text not null default '',
    bio          text not null default '' check (length(bio) <= 200),
    plan         text not null default 'beta',          -- billing comes later; the app only reads this
    invite_code  text,
    disabled     boolean not null default false,        -- set by an admin: the app signs this user out
    delete_requested_at timestamptz,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);
alter table public.profiles enable row level security;
drop policy if exists "own profile: read" on public.profiles;
create policy "own profile: read" on public.profiles for select to authenticated using (id = auth.uid());
drop policy if exists "own profile: update" on public.profiles;
create policy "own profile: update" on public.profiles for update to authenticated
    using (id = auth.uid()) with check (id = auth.uid());
-- a user edits these columns only; plan, disabled, invite_code and email are the server's
revoke all on public.profiles from anon, authenticated;
grant select on public.profiles to authenticated;
grant update (name, dj_name, bio, delete_requested_at) on public.profiles to authenticated;

create or replace function public.touch_updated_at() returns trigger
language plpgsql as $$ begin new.updated_at := now(); return new; end $$;
drop trigger if exists profiles_touch on public.profiles;
create trigger profiles_touch before update on public.profiles
    for each row execute function public.touch_updated_at();

-- ------------------------------------------------------------------ sign-up needs a one-time invite
-- Runs inside the same transaction that creates the auth user, so two people can never use one code:
-- the row is locked, checked and marked used, or the whole sign-up fails and nothing is kept.
create or replace function public.redeem_invite_on_signup() returns trigger
language plpgsql security definer set search_path = public as $$
declare
    wanted text := public.clean_invite(new.raw_user_meta_data ->> 'invite_code');
    inv    public.invite_codes%rowtype;
begin
    if wanted = '' then
        raise exception 'invite_required' using errcode = 'P0001';
    end if;
    select * into inv from public.invite_codes where code = wanted for update;
    if not found or inv.used_at is not null or (inv.expires_at is not null and inv.expires_at <= now()) then
        raise exception 'invite_invalid' using errcode = 'P0001';
    end if;
    update public.invite_codes set used_by = new.id, used_email = new.email, used_at = now() where code = wanted;
    insert into public.profiles (id, email, name, invite_code)
    values (new.id, new.email, left(coalesce(new.raw_user_meta_data ->> 'name', ''), 120), wanted);
    return new;
end $$;
revoke all on function public.redeem_invite_on_signup() from public;
drop trigger if exists digmart_redeem_invite on auth.users;
create trigger digmart_redeem_invite after insert on auth.users
    for each row execute function public.redeem_invite_on_signup();

-- keep the profile's copy of the email in step when the user changes it
create or replace function public.sync_profile_email() returns trigger
language plpgsql security definer set search_path = public as $$
begin update public.profiles set email = new.email where id = new.id; return new; end $$;
revoke all on function public.sync_profile_email() from public;
drop trigger if exists digmart_sync_email on auth.users;
create trigger digmart_sync_email after update of email on auth.users
    for each row when (old.email is distinct from new.email) execute function public.sync_profile_email();

-- ------------------------------------------------------------------ devices (which installs a user runs)
create table if not exists public.devices (
    user_id      uuid not null references auth.users (id) on delete cascade,
    device_id    text not null check (length(device_id) between 8 and 64),   -- random per install, not hardware
    platform     text not null default '',
    app_version  text not null default '',
    first_seen   timestamptz not null default now(),
    last_seen    timestamptz not null default now(),
    primary key (user_id, device_id)
);
alter table public.devices enable row level security;
drop policy if exists "own devices: read" on public.devices;
create policy "own devices: read" on public.devices for select to authenticated using (user_id = auth.uid());
revoke all on public.devices from anon, authenticated;
grant select on public.devices to authenticated;

-- The app calls this when it starts: records the install and says whether the account may keep going.
create or replace function public.check_in(device_id text, platform text, app_version text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); p public.profiles%rowtype;
begin
    if me is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
    insert into public.devices (user_id, device_id, platform, app_version)
    values (me, left(check_in.device_id, 64), left(check_in.platform, 40), left(check_in.app_version, 40))
    on conflict on constraint devices_pkey do update
        set last_seen = now(), platform = excluded.platform, app_version = excluded.app_version;
    select * into p from public.profiles where id = me;
    return jsonb_build_object('plan', p.plan, 'disabled', coalesce(p.disabled, false));
end $$;
revoke all on function public.check_in(text, text, text) from public;
grant execute on function public.check_in(text, text, text) to authenticated;

-- ------------------------------------------------------------------ reports (bugs and crashes)
create table if not exists public.reports (
    id           bigint generated always as identity primary key,
    user_id      uuid not null default auth.uid() references auth.users (id) on delete cascade,
    kind         text not null default 'report' check (kind in ('report', 'crash')),
    note         text not null default '' check (length(note) <= 4000),
    app_version  text not null default '',
    platform     text not null default '',
    device_id    text not null default '',
    file_path    text not null default '',              -- object in the private "reports" bucket
    status       text not null default 'new',           -- new / seen / fixed, set by an admin
    created_at   timestamptz not null default now()
);
create index if not exists reports_new on public.reports (created_at desc) where status = 'new';
alter table public.reports enable row level security;
drop policy if exists "own reports: file" on public.reports;
create policy "own reports: file" on public.reports for insert to authenticated with check (user_id = auth.uid());
revoke all on public.reports from anon, authenticated;
grant insert (kind, note, app_version, platform, device_id, file_path) on public.reports to authenticated;

-- the zips: a private bucket; a user may only add files under a folder named with their own user id
insert into storage.buckets (id, name, public, file_size_limit)
values ('reports', 'reports', false, 20971520)
on conflict (id) do update set public = false, file_size_limit = 20971520;
drop policy if exists "reports: upload into own folder" on storage.objects;
create policy "reports: upload into own folder" on storage.objects for insert to authenticated
    with check (bucket_id = 'reports' and (storage.foldername(name))[1] = auth.uid()::text);

-- ------------------------------------------------------------------ for the admin tool
create or replace view public.beta_users with (security_invoker = true) as
    select p.id, p.email, p.name, p.dj_name, p.plan, p.disabled, p.invite_code, p.created_at,
           u.email_confirmed_at, u.last_sign_in_at,
           (select max(d.last_seen) from public.devices d where d.user_id = p.id) as last_seen,
           (select count(*) from public.devices d where d.user_id = p.id) as devices,
           (select count(*) from public.reports r where r.user_id = p.id) as reports
    from public.profiles p join auth.users u on u.id = p.id;
revoke all on public.beta_users from anon, authenticated;
