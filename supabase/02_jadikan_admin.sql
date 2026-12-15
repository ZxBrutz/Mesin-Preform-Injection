-- =====================================================================
-- 02_jadikan_admin.sql  |  Menjadikan akun Anda admin + memberi NAMA login
-- Jalankan setelah 01_setup.sql.
-- Ganti 2 nilai di bawah:
--   'EMAIL-AKUN-ADMIN-ANDA'  -> email akun admin yang sudah ada di Authentication > Users
--   'Nama Anda'              -> nama yang akan dipilih saat login (misalnya 'Patrick')
-- =====================================================================
update public.profiles
   set role = 'admin', active = true, username = 'Nama Anda'
 where login_email = 'EMAIL-AKUN-ADMIN-ANDA';

-- (Opsional) hapus akun uji coba versi 1 yang tidak dipakai lagi.
-- Hapus tanda -- di depan baris berikut dan isi email-emailnya:
-- delete from auth.users where email in ('email-uji-1', 'email-uji-2');

-- Cek hasilnya: akun Anda harus berperan admin
select username, login_email, role, active from public.profiles order by role, username;
