-- =====================================================================
-- 01_setup.sql  |  PM Mesin Injection versi 2 (login nama + password)
-- Jalankan di Supabase > SQL Editor, satu kali, klik Run.
--
-- PERHATIAN: skrip ini MENGHAPUS tabel versi lama beserta isinya
-- (data uji coba), lalu membuat ulang semuanya. Akun login tetap ada.
-- =====================================================================

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;

-- ---------------------------------------------------------------------
-- 0. Bersihkan versi lama
-- ---------------------------------------------------------------------
drop view  if exists public.pm_schedule;
drop table if exists public.work_orders  cascade;
drop table if exists public.pm_standards cascade;
drop table if exists public.pm_items     cascade;
drop table if exists public.components   cascade;
drop table if exists public.parts        cascade;
drop table if exists public.zones        cascade;
drop table if exists public.machines     cascade;
drop table if exists public.profiles     cascade;
drop function if exists public.pm_standards_touch() cascade;
drop function if exists public.work_orders_rules() cascade;
drop function if exists public.work_orders_follow_up() cascade;

create or replace function public.today_wib()
returns date language sql stable as $$
  select (now() at time zone 'Asia/Jakarta')::date
$$;

-- ---------------------------------------------------------------------
-- 1. Pengguna: login dengan NAMA + password (email dibuat otomatis, tidak terlihat)
-- ---------------------------------------------------------------------
create table public.profiles (
  id          uuid primary key references auth.users(id) on delete cascade,
  username    text not null,
  login_email text not null,
  role        text not null default 'pending'
              check (role in ('admin','operator','viewer','pending')),
  active      boolean not null default true,
  created_at  timestamptz not null default now()
);
create unique index profiles_username_uq on public.profiles (lower(username));

-- Akun baru selalu 'pending' (tanpa akses) sampai admin memberi peran
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
declare uname text;
begin
  uname := coalesce(nullif(trim(new.raw_user_meta_data->>'username'),''), split_part(new.email,'@',1));
  if exists (select 1 from public.profiles where lower(username) = lower(uname)) then
    uname := uname || '-' || substr(new.id::text,1,4);
  end if;
  insert into public.profiles (id, username, login_email, role)
  values (new.id, uname, new.email, 'pending')
  on conflict (id) do nothing;
  return new;
end $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Akun yang sudah ada (dari versi 1) dibuatkan profil lagi
insert into public.profiles (id, username, login_email, role)
select u.id,
       split_part(u.email,'@',1) || case when count(*) over (partition by lower(split_part(u.email,'@',1))) > 1
                                         then '-' || substr(u.id::text,1,4) else '' end,
       u.email, 'pending'
  from auth.users u
on conflict (id) do nothing;

-- Peran user yang login; NULL bila nonaktif atau masih pending
create or replace function public.my_role()
returns text language sql stable security definer set search_path = public as $$
  select role from public.profiles
   where id = auth.uid() and active and role <> 'pending'
$$;

create or replace function public.my_name()
returns text language sql stable security definer set search_path = public as $$
  select username from public.profiles where id = auth.uid()
$$;

-- Daftar nama untuk layar login (hanya nama, tanpa data lain)
create or replace function public.login_names()
returns table (username text) language sql stable security definer set search_path = public as $$
  select username from public.profiles
   where active and role in ('admin','operator','viewer')
   order by lower(username)
$$;

create or replace function public.login_email(p_username text)
returns text language sql stable security definer set search_path = public as $$
  select login_email from public.profiles
   where lower(username) = lower(trim(p_username)) and active and role <> 'pending'
$$;

-- Admin: aktifkan akun baru dan beri peran
create or replace function public.admin_set_user(p_id uuid, p_username text, p_role text, p_active boolean)
returns void language plpgsql security definer set search_path = public, auth as $$
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Hanya admin'; end if;
  if p_role not in ('admin','operator','viewer') then raise exception 'Peran tidak dikenal'; end if;
  if coalesce(trim(p_username),'') = '' then raise exception 'Nama wajib diisi'; end if;
  if exists (select 1 from public.profiles where lower(username) = lower(trim(p_username)) and id <> p_id) then
    raise exception 'Nama "%" sudah dipakai', trim(p_username);
  end if;
  update public.profiles set username = trim(p_username), role = p_role, active = p_active where id = p_id;
  update auth.users set email_confirmed_at = coalesce(email_confirmed_at, now()) where id = p_id;
end $$;

-- Admin: atur ulang password pengguna lain
create or replace function public.admin_set_password(p_id uuid, p_password text)
returns void language plpgsql security definer set search_path = public, extensions, auth as $$
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Hanya admin'; end if;
  if length(coalesce(p_password,'')) < 6 then raise exception 'Password minimal 6 karakter'; end if;
  update auth.users set encrypted_password = extensions.crypt(p_password, extensions.gen_salt('bf')),
         updated_at = now() where id = p_id;
end $$;

-- Admin: hapus akun (riwayat pekerjaan tetap tersimpan dengan namanya)
create or replace function public.admin_delete_user(p_id uuid)
returns void language plpgsql security definer set search_path = public, auth as $$
begin
  if public.my_role() is distinct from 'admin' then raise exception 'Hanya admin'; end if;
  if p_id = auth.uid() then raise exception 'Tidak bisa menghapus akun sendiri'; end if;
  delete from auth.users where id = p_id;
end $$;

-- Cek nama sebelum membuat akun
create or replace function public.username_taken(p_username text)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.profiles where lower(username) = lower(trim(p_username)))
$$;

-- ---------------------------------------------------------------------
-- 2. Mesin dan area (tetap)
-- ---------------------------------------------------------------------
create table public.machines (
  id text primary key, name text not null, cavity int, sort int not null default 0
);
create table public.zones (
  id text primary key, no int not null, name text not null, description text
);

insert into public.machines (id, name, cavity, sort) values
  ('hy300','HY300EcoSys',72,1), ('hy400e','HY400Epioneer',128,2), ('h400e','HY400Epioneer New',128,3);

insert into public.zones (id, no, name, description) values
  ('load',1,'Autoloader','Penghisap material dari dryer atau box ke hopper mesin.'),
  ('dry',2,'Dryer, Dehumidifier','Mengeringkan material sebelum masuk mesin.'),
  ('inj',3,'Injection Unit (Barrel & Heater)','Melelehkan dan menyuntikkan material ke mold.'),
  ('clamp',4,'Clamping & Mold','Membuka, menutup dan mengunci mold, lalu mengeluarkan produk.'),
  ('hyd',5,'Hydraulic & Servo','Sumber tenaga gerak mesin: oli, pompa dan motor servo.'),
  ('cool',6,'Cooling Line','Air pendingin untuk mold dan oil cooler.'),
  ('vac',7,'Vacuum','Pompa vakum dan saluran untuk sistem penghisap.');

-- ---------------------------------------------------------------------
-- 3. Daftar part/komponen: diisi MANUAL oleh admin, per mesin dan area
-- ---------------------------------------------------------------------
create table public.components (
  id          uuid primary key default gen_random_uuid(),
  machine_id  text not null references public.machines(id),
  zone_id     text not null references public.zones(id),
  name        text not null check (length(trim(name)) > 0),
  active      boolean not null default true,
  is_sample   boolean not null default false,
  created_at  timestamptz not null default now()
);
create unique index components_uq on public.components (machine_id, zone_id, lower(name));

-- ---------------------------------------------------------------------
-- 4. Daftar PM: diisi MANUAL oleh admin (pekerjaan + standar hari)
-- ---------------------------------------------------------------------
create table public.pm_items (
  id            uuid primary key default gen_random_uuid(),
  machine_id    text not null references public.machines(id),
  zone_id       text not null references public.zones(id),
  component_id  uuid references public.components(id) on delete set null,
  name          text not null check (length(trim(name)) > 0),
  checklist     text[] not null default '{}',
  interval_days int  not null check (interval_days between 1 and 1095),
  warn_days     int  not null check (warn_days >= 0),
  base_date     date not null default public.today_wib(),
  active        boolean not null default true,
  sort          int not null default 0,
  is_sample     boolean not null default false,
  updated_at    timestamptz not null default now(),
  updated_by    uuid default auth.uid(),
  check (warn_days < interval_days)
);

create or replace function public.pm_items_touch()
returns trigger language plpgsql as $$
begin
  if new.base_date > public.today_wib() then
    raise exception 'Tanggal acuan tidak boleh setelah hari ini';
  end if;
  new.name := trim(new.name);
  new.updated_at := now();
  new.updated_by := auth.uid();
  return new;
end $$;
create trigger trg_pm_items_touch before insert or update on public.pm_items
  for each row execute function public.pm_items_touch();

-- ---------------------------------------------------------------------
-- 5. Work order (PM dan kerusakan)
-- ---------------------------------------------------------------------
create table public.work_orders (
  id              uuid primary key default gen_random_uuid(),
  type            text not null check (type in ('PM','CM')),
  machine_id      text not null references public.machines(id),
  zone_id         text references public.zones(id),
  component_id    uuid references public.components(id) on delete set null,
  component_name  text,                 -- disalin, tetap ada walau part dihapus
  pm_item_id      uuid references public.pm_items(id) on delete set null,
  item_name       text,                 -- nama pekerjaan PM, disalin
  work_date       date not null,
  technician      text,                 -- otomatis = nama user yang login
  result          text check (result in ('OK','Diganti','Perlu tindak lanjut')),
  checklist_done  boolean[],
  planned_due     date,
  variance_days   int,
  next_due        date,
  photo_before    text,
  photo_after     text,
  priority        text check (priority in ('Rendah','Sedang','Tinggi')),
  symptom         text,
  action          text,
  status          text not null default 'Open'
                  check (status in ('Open','Dikerjakan','Tunggu sparepart','Selesai')),
  closed_date     date,
  spare_part      text,
  downtime_min    int not null default 0 check (downtime_min between 0 and 1440),
  note            text,
  follow_up_of    uuid references public.work_orders(id) on delete set null,
  is_sample       boolean not null default false,
  created_by      uuid default auth.uid(),
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index wo_item_idx on public.work_orders (pm_item_id, work_date desc);
create index wo_date_idx on public.work_orders (work_date desc);

-- LOGIKA OTOMATIS: PM berikutnya = tanggal AKTUAL + standar hari
create or replace function public.work_orders_rules()
returns trigger language plpgsql security definer set search_path = public as $$
declare
  it        public.pm_items%rowtype;
  prev_last date;
begin
  new.updated_at := now();
  if new.technician is null or trim(new.technician) = '' then
    new.technician := public.my_name();
  end if;
  if new.technician is null then raise exception 'Nama teknisi tidak diketahui'; end if;
  if new.work_date > public.today_wib() then
    raise exception 'Tanggal tidak boleh setelah hari ini';
  end if;
  if new.component_id is not null then
    select name, zone_id into new.component_name, new.zone_id from public.components where id = new.component_id;
  end if;

  if new.type = 'PM' then
    if new.pm_item_id is null and tg_op = 'INSERT' then raise exception 'PM wajib memilih pekerjaan'; end if;
    if new.photo_before is null or new.photo_after is null then
      raise exception 'PM wajib menyertakan foto before dan after';
    end if;
    new.result := coalesce(new.result, 'OK');
    if new.result = 'Diganti' and coalesce(trim(new.spare_part),'') = '' then
      raise exception 'Hasil Diganti wajib mengisi sparepart';
    end if;
    if new.result = 'Perlu tindak lanjut' and coalesce(trim(new.note),'') = '' then
      raise exception 'Tulis temuan yang perlu ditindaklanjuti di catatan';
    end if;

    select * into it from public.pm_items where id = new.pm_item_id;
    if found then
      new.machine_id := it.machine_id;
      new.zone_id := it.zone_id;
      new.item_name := it.name;
      new.component_id := coalesce(new.component_id, it.component_id);
      if new.component_id is not null and new.component_name is null then
        select name into new.component_name from public.components where id = new.component_id;
      end if;
      select max(w.work_date) into prev_last from public.work_orders w
       where w.type = 'PM' and w.pm_item_id = new.pm_item_id and w.id <> new.id;
      if prev_last is not null and new.work_date < prev_last then
        raise exception 'Tanggal aktual tidak boleh sebelum PM terakhir pekerjaan ini (%)', to_char(prev_last,'DD-MM-YYYY');
      end if;
      if tg_op = 'INSERT' then
        new.planned_due := coalesce(prev_last, it.base_date) + it.interval_days;
      end if;
      new.variance_days := new.work_date - new.planned_due;
      new.next_due := new.work_date + it.interval_days;
    end if;
    new.status := 'Selesai';
    new.closed_date := new.work_date;
  else
    if coalesce(trim(new.symptom),'') = '' then raise exception 'Isi kerusakan atau gejalanya'; end if;
    if new.status = 'Selesai' then
      if coalesce(trim(new.action),'') = '' then
        raise exception 'Isi tindakan perbaikan sebelum menutup kerusakan';
      end if;
      new.closed_date := coalesce(new.closed_date, public.today_wib());
    else
      new.closed_date := null;
    end if;
  end if;
  return new;
end $$;
create trigger trg_work_orders_rules before insert or update on public.work_orders
  for each row execute function public.work_orders_rules();

-- Hasil "Perlu tindak lanjut" otomatis membuka laporan kerusakan
create or replace function public.work_orders_follow_up()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.type = 'PM' and new.result = 'Perlu tindak lanjut'
     and not exists (select 1 from public.work_orders where follow_up_of = new.id) then
    insert into public.work_orders (type, machine_id, zone_id, component_id, work_date, technician,
                                    priority, symptom, status, follow_up_of, created_by, is_sample)
    values ('CM', new.machine_id, new.zone_id, new.component_id, new.work_date, new.technician,
            'Sedang', 'Tindak lanjut PM ' || coalesce(new.item_name,'') || ': ' || new.note, 'Open',
            new.id, new.created_by, new.is_sample);
  end if;
  return null;
end $$;
create trigger trg_work_orders_follow_up after insert or update of result on public.work_orders
  for each row execute function public.work_orders_follow_up();

-- ---------------------------------------------------------------------
-- 6. View jadwal PM: jatuh tempo + status dihitung otomatis
-- ---------------------------------------------------------------------
create view public.pm_schedule with (security_invoker = true) as
with last_pm as (
  select pm_item_id, max(work_date) as last_done
    from public.work_orders where type = 'PM' and pm_item_id is not null
   group by pm_item_id
), base as (
  select i.id as item_id, i.machine_id, m.name as machine_name, m.sort as machine_sort,
         i.zone_id, z.no as zone_no, z.name as zone_name,
         i.component_id, c.name as component_name,
         i.name as item_name, i.checklist, i.interval_days, i.warn_days, i.base_date, i.active, i.sort,
         l.last_done,
         coalesce(l.last_done, i.base_date) + i.interval_days as due_date
    from public.pm_items i
    join public.machines m on m.id = i.machine_id
    join public.zones z on z.id = i.zone_id
    left join public.components c on c.id = i.component_id
    left join last_pm l on l.pm_item_id = i.id
)
select b.*, b.due_date - public.today_wib() as days_left,
       case when not b.active then 'Nonaktif'
            when b.due_date <  public.today_wib() then 'Terlambat'
            when b.due_date =  public.today_wib() then 'Hari ini'
            when b.due_date - public.today_wib() <= b.warn_days then 'Segera'
            else 'Aman' end as status
  from base b;

-- ---------------------------------------------------------------------
-- 7. Hak akses
-- ---------------------------------------------------------------------
alter table public.profiles    enable row level security;
alter table public.machines    enable row level security;
alter table public.zones       enable row level security;
alter table public.components  enable row level security;
alter table public.pm_items    enable row level security;
alter table public.work_orders enable row level security;

create policy "profil sendiri atau user aktif" on public.profiles for select to authenticated
  using (id = auth.uid() or public.my_role() is not null);

create policy "mesin dibaca" on public.machines for select to authenticated using (public.my_role() is not null);
create policy "area dibaca"  on public.zones    for select to authenticated using (public.my_role() is not null);

create policy "part dibaca" on public.components for select to authenticated using (public.my_role() is not null);
create policy "part diubah admin" on public.components for all to authenticated
  using (public.my_role() = 'admin') with check (public.my_role() = 'admin');

create policy "pm dibaca" on public.pm_items for select to authenticated using (public.my_role() is not null);
create policy "pm diubah admin" on public.pm_items for all to authenticated
  using (public.my_role() = 'admin') with check (public.my_role() = 'admin');

create policy "wo dibaca" on public.work_orders for select to authenticated using (public.my_role() is not null);
create policy "wo diisi" on public.work_orders for insert to authenticated
  with check (public.my_role() in ('admin','operator'));
create policy "wo diperbarui" on public.work_orders for update to authenticated
  using (public.my_role() in ('admin','operator')) with check (public.my_role() in ('admin','operator'));
create policy "wo dihapus admin" on public.work_orders for delete to authenticated
  using (public.my_role() = 'admin');

grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on public.profiles, public.machines, public.zones,
  public.components, public.pm_items, public.work_orders to authenticated;
grant select on public.pm_schedule to authenticated;
revoke all on public.profiles, public.machines, public.zones, public.components,
  public.pm_items, public.work_orders, public.pm_schedule from anon;
revoke all on function public.admin_set_user(uuid,text,text,boolean), public.admin_set_password(uuid,text),
  public.admin_delete_user(uuid), public.username_taken(text) from public, anon;
grant execute on function public.login_names(), public.login_email(text) to anon, authenticated;
grant execute on function public.my_role(), public.my_name(), public.today_wib(),
  public.admin_set_user(uuid,text,text,boolean), public.admin_set_password(uuid,text),
  public.admin_delete_user(uuid), public.username_taken(text) to authenticated;

-- ---------------------------------------------------------------------
-- 8. Tempat foto (bucket privat, maks 5 MB per foto)
-- ---------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('pm-photos','pm-photos', false, 5242880, array['image/jpeg','image/png','image/webp'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "foto dilihat user login" on storage.objects;
drop policy if exists "foto diunggah admin operator" on storage.objects;
drop policy if exists "foto dihapus admin" on storage.objects;
create policy "foto dilihat user login" on storage.objects for select to authenticated
  using (bucket_id = 'pm-photos' and public.my_role() is not null);
create policy "foto diunggah admin operator" on storage.objects for insert to authenticated
  with check (bucket_id = 'pm-photos' and public.my_role() in ('admin','operator'));
create policy "foto dihapus admin" on storage.objects for delete to authenticated
  using (bucket_id = 'pm-photos' and public.my_role() = 'admin');

-- Cek: tampilkan akun yang ada (semua masih 'pending' sampai 02 dijalankan)
select username, login_email, role from public.profiles order by username;
