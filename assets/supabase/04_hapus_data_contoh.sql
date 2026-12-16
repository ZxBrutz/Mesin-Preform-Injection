-- =====================================================================
-- 04_hapus_data_contoh.sql  |  Membersihkan data simulasi
-- Menghapus semua part, daftar PM dan riwayat contoh (is_sample = true).
-- Data yang Anda isi sendiri lewat aplikasi TIDAK ikut terhapus.
-- =====================================================================
delete from public.work_orders where is_sample;
delete from public.pm_items    where is_sample;
delete from public.components  where is_sample;

select (select count(*) from public.components) as part,
       (select count(*) from public.pm_items) as daftar_pm,
       (select count(*) from public.work_orders) as riwayat;
