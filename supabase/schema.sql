-- M-Shamba database. Supabase dashboard > SQL Editor > paste all of this > Run.
-- Safe to run again: it only creates what is missing.

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text, phone text, district text,
  language text not null default 'en' check (language in ('en','lg','sw')),
  role text not null default 'farmer' check (role in ('farmer','admin')),
  consent_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.gardens (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  crop text not null check (crop in ('maize','beans','matooke','cassava','coffee')),
  acres numeric not null default 1 check (acres between 0.5 and 20),
  region text not null default 'c' check (region in ('c','w','e','n')),
  planting_date date not null default current_date,
  created_at timestamptz not null default now(),
  unique (user_id, crop)
);

create table if not exists public.step_progress (
  garden_id uuid not null references public.gardens(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  step_index int not null check (step_index between 0 and 5),
  done boolean not null default false,
  done_at timestamptz,
  primary key (garden_id, step_index)
);

create table if not exists public.prices (
  id text primary key, p text not null, w text default '', d text default '',
  t text default '', k text default '', n int, sort int default 0, source_url text
);

-- Is the current user an admin? (security definer so the policies below cannot loop)
create or replace function public.is_admin() returns boolean
language sql security definer set search_path = public stable as $$
  select exists (select 1 from public.profiles where id = auth.uid() and role = 'admin')
$$;

-- When someone signs up, copy their form answers into profiles.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, full_name, phone, district, language, consent_at)
  values (new.id, new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'phone',
          new.raw_user_meta_data->>'district',
          case when new.raw_user_meta_data->>'language' in ('en','lg','sw')
               then new.raw_user_meta_data->>'language' else 'en' end,
          case when new.raw_user_meta_data->>'consent' = 'true' then now() end);
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- Access rules (row level security): farmers see only their own rows, admins see all.
alter table public.profiles      enable row level security;
alter table public.gardens       enable row level security;
alter table public.step_progress enable row level security;
alter table public.prices        enable row level security;

drop policy if exists "profiles read"   on public.profiles;
drop policy if exists "profiles update" on public.profiles;
create policy "profiles read"   on public.profiles for select using (id = auth.uid() or public.is_admin());
create policy "profiles update" on public.profiles for update using (id = auth.uid()) with check (id = auth.uid());
-- Farmers may edit only these columns. They can never change their own role.
revoke update on public.profiles from anon, authenticated;
grant  update (full_name, phone, district, language) on public.profiles to authenticated;

drop policy if exists "gardens own"   on public.gardens;
drop policy if exists "gardens admin" on public.gardens;
create policy "gardens own"   on public.gardens for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "gardens admin" on public.gardens for select using (public.is_admin());

drop policy if exists "steps own"   on public.step_progress;
drop policy if exists "steps admin" on public.step_progress;
create policy "steps own" on public.step_progress for all using (user_id = auth.uid())
  with check (user_id = auth.uid() and exists (select 1 from public.gardens g where g.id = garden_id and g.user_id = auth.uid()));
create policy "steps admin" on public.step_progress for select using (public.is_admin());

drop policy if exists "prices read"  on public.prices;
drop policy if exists "prices admin" on public.prices;
create policy "prices read"  on public.prices for select using (true);
create policy "prices admin" on public.prices for all using (public.is_admin()) with check (public.is_admin());

-- Monitoring views (they follow the same access rules: only admins see everyone).
create or replace view public.farmer_progress with (security_invoker = true) as
select g.id as garden_id, p.id as user_id, p.full_name, p.phone, p.district, p.language,
       g.crop, g.acres, g.region, g.planting_date,
       count(*) filter (where sp.done) as steps_done,
       6 as steps_total,
       round(100.0 * count(*) filter (where sp.done) / 6) as percent_done,
       greatest(g.created_at, max(sp.done_at)) as last_activity
from public.gardens g
join public.profiles p on p.id = g.user_id
left join public.step_progress sp on sp.garden_id = g.id
group by g.id, p.id;

create or replace view public.farmer_summary with (security_invoker = true) as
select p.id, p.full_name, p.phone, p.district, p.language, p.role, p.created_at as signed_up,
       (p.consent_at is not null) as consented,
       count(fp.garden_id) as gardens,
       coalesce(round(avg(fp.percent_done)), 0) as avg_percent,
       max(fp.last_activity) as last_activity
from public.profiles p
left join public.farmer_progress fp on fp.user_id = p.id
group by p.id;

revoke all on public.farmer_progress, public.farmer_summary from anon;
grant select on public.farmer_progress, public.farmer_summary to authenticated;

-- Starting prices (Farmgain Africa, Aug 2026; groundnuts Jul 2026). Edit later from the admin dashboard.
insert into public.prices (id,p,w,d,t,k,n,sort,source_url) values
('maize_kla','1,000–1,250','Kampala','Aug 2026','up','maize',null,1,'https://farmgainafrica.org/market-outlook-report-august2026/'),
('maize_gulu','1,000','Gulu · Rakai · Kyotera','Aug 2026','','maize',null,2,null),
('maize_lira','1,100','Lira','Aug 2026','','maize',null,3,null),
('maize_arua','1,400–1,500','Arua','Aug 2026','','maize',null,4,null),
('maize_nak','1,500','Nakapiripirit (Karamoja)','Aug 2026','','maize',null,5,null),
('beans_y','3,900–4,000','Kampala','Aug 2026','up','beans',null,6,null),
('beans_s','3,600–3,800','Kampala','Aug 2026','up','beans',null,7,null),
('beans_l','3,200–3,400','Kampala','Aug 2026','up','beans',null,8,null),
('cassava_busia','1,200','Busia','Aug 2026','','cassava',null,9,null),
('gnuts','4,500–5,000','Uganda','Jul 2026','up','',null,10,null),
('dap','180,000','Uganda','Aug 2026','dn','',180000,11,null),
('urea','250,000','Uganda','Aug 2026','up','',250000,12,null),
('npk','140,000','Uganda','Aug 2026','dn','',140000,13,null)
on conflict (id) do nothing;

-- AFTER you create your own account in the app, make yourself the admin (put your email in):
-- update public.profiles set role = 'admin' where id = (select id from auth.users where email = 'you@example.com');
