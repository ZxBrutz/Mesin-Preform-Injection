-- =====================================================================
-- 06_operator_tanpa_password.sql  |  Operator cukup pilih nama, admin tetap pakai password
-- Jalankan SETELAH 01, 02 (dan 05 bila sudah dijalankan). Aman dijalankan ulang.
--
-- Yang dilakukan:
--  1. Membuat daftar nama operator (diisi admin di menu Pengguna).
--  2. Membuat SATU akun operator bersama yang dipakai aplikasi di belakang layar.
--     >>> GANTI password di bawah, lalu tulis password yang sama di Secrets Streamlit <<<
--  3. Memindahkan akun operator yang dibuat 05 menjadi nama di daftar, lalu menghapus akunnya.
--  4. Layar login admin hanya menampilkan admin dan viewer.
-- =====================================================================

-- 1. Daftar nama operator
create table if not exists public.operator_names (
  id         uuid primary key default gen_random_uuid(),
  name       text not null check (length(trim(name)) > 0),
  active     boolean not null default true,
  created_at timestamptz not null default now()
);
create unique index if not exists operator_names_uq on public.operator_names (lower(name));
alter table public.operator_names enable row level security;
drop policy if exists "nama operator dibaca" on public.operator_names;
drop policy if exists "nama operator diubah admin" on public.operator_names;
create policy "nama operator dibaca" on public.operator_names for select to authenticated
  using (public.my_role() is not null);
create policy "nama operator diubah admin" on public.operator_names for all to authenticated
  using (public.my_role() = 'admin') with check (public.my_role() = 'admin');
grant select, insert, update, delete on public.operator_names to authenticated;
revoke all on public.operator_names from anon;

-- 2. Akun operator bersama
do $$
declare
  pw  text := 'GANTI-PASSWORD-LAPANGAN';   -- <<< ganti, minimal 8 karakter
  uid uuid;
begin
  if pw = 'GANTI-PASSWORD-LAPANGAN' or length(pw) < 8 then
    raise exception 'Ganti dulu password akun lapangan di baris "pw" (minimal 8 karakter)';
  end if;
  select id into uid from auth.users where email = 'lapangan@pm.example.com';
  if uid is null then
    uid := gen_random_uuid();
    insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                            raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
                            confirmation_token, email_change, email_change_token_new, recovery_token)
    values ('00000000-0000-0000-0000-000000000000', uid, 'authenticated', 'authenticated',
            'lapangan@pm.example.com', extensions.crypt(pw, extensions.gen_salt('bf')), now(),
            '{"provider":"email","providers":["email"]}'::jsonb,
            '{"username":"Operator Lapangan"}'::jsonb, now(), now(), '', '', '', '');
    insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
    values (gen_random_uuid(), uid, uid::text,
            jsonb_build_object('sub', uid::text, 'email', 'lapangan@pm.example.com', 'email_verified', true),
            'email', now(), now(), now());
  else
    update auth.users set encrypted_password = extensions.crypt(pw, extensions.gen_salt('bf')), updated_at = now()
     where id = uid;
  end if;
  update public.profiles set username = 'Operator Lapangan', role = 'operator', active = true where id = uid;
end $$;

-- 3. Akun operator dari 05 -> jadi nama di daftar, akunnya dihapus
insert into public.operator_names (name)
select username from public.profiles
 where role = 'operator' and login_email <> 'lapangan@pm.example.com'
on conflict do nothing;
delete from auth.users
 where id in (select id from public.profiles
               where role = 'operator' and login_email <> 'lapangan@pm.example.com');

-- 4. Layar login admin: hanya admin dan viewer
create or replace function public.login_names()
returns table (username text) language sql stable security definer set search_path = public as $$
  select username from public.profiles
   where active and role in ('admin','viewer')
   order by lower(username)
$$;
grant execute on function public.login_names() to anon, authenticated;

-- Aturan work order: operator wajib memakai nama dari daftar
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
  -- Operator lapangan (tanpa password) wajib memakai nama dari daftar operator
  if public.my_role() = 'operator' and tg_op = 'INSERT' and not exists (
       select 1 from public.operator_names o where lower(o.name) = lower(trim(new.technician)) and o.active) then
    raise exception 'Nama operator "%" tidak ada di daftar atau nonaktif', new.technician;
  end if;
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

-- Cek hasil
select 'akun' as jenis, username as nama, role as peran from public.profiles
union all
select 'nama operator', name, case when active then 'aktif' else 'nonaktif' end from public.operator_names
order by 1, 3, 2;
