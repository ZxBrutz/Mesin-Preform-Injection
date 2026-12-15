-- =====================================================================
-- 05_tambah_pengguna.sql  |  Membuat banyak akun sekaligus (nama + password)
-- Jalankan SETELAH 01_setup.sql dan 02_jadikan_admin.sql.
--
-- Isi daftar di bawah: ('Nama login', 'password', 'peran')
--   peran: 'admin' atau 'operator' atau 'viewer'
--   password minimal 6 karakter
-- Nama yang sudah ada akan dilewati, jadi aman dijalankan ulang.
-- Pakai file ini untuk akun ADMIN / VIEWER (login dengan password).
-- Operator tidak perlu akun: isi namanya di aplikasi, menu Pengguna > Nama operator
-- (setelah 06_operator_tanpa_password.sql dijalankan).
-- =====================================================================
do $$
declare
  r   record;
  uid uuid;
  em  text;
begin
  for r in select * from (values
    -- >>> UBAH DAFTAR INI <<<
    ('Admin Dua',  'ganti123', 'admin')
    -- <<< sampai sini (baris terakhir tanpa koma)
  ) as v(nama, pw, peran)
  loop
    if r.peran not in ('admin','operator','viewer') then
      raise exception 'Peran "%" untuk % tidak dikenal', r.peran, r.nama;
    end if;
    if length(r.pw) < 6 then
      raise exception 'Password % minimal 6 karakter', r.nama;
    end if;
    if exists (select 1 from public.profiles where lower(username) = lower(trim(r.nama))) then
      raise notice 'Lewati %, nama sudah ada', r.nama;
      continue;
    end if;

    uid := gen_random_uuid();
    em  := 'u' || substr(replace(uid::text, '-', ''), 1, 10) || '@pm.example.com';

    insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                            raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
                            confirmation_token, email_change, email_change_token_new, recovery_token)
    values ('00000000-0000-0000-0000-000000000000', uid, 'authenticated', 'authenticated', em,
            extensions.crypt(r.pw, extensions.gen_salt('bf')), now(),
            '{"provider":"email","providers":["email"]}'::jsonb,
            jsonb_build_object('username', trim(r.nama)), now(), now(), '', '', '', '');

    insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
    values (gen_random_uuid(), uid, uid::text,
            jsonb_build_object('sub', uid::text, 'email', em, 'email_verified', true),
            'email', now(), now(), now());

    update public.profiles set username = trim(r.nama), role = r.peran, active = true where id = uid;
  end loop;
end $$;

-- Cek hasilnya
select username as nama, role as peran, active as aktif
  from public.profiles order by role, username;
