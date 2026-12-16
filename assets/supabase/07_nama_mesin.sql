-- =====================================================================
-- 07_nama_mesin.sql  |  Mengganti nama mesin ketiga menjadi HY400Epioneer New
-- Aman dijalankan ulang. Daftar PM, part dan riwayat mesin ini tidak berubah.
-- =====================================================================
update public.machines set name = 'HY400Epioneer New', cavity = 128 where id = 'h400e';

select name as mesin, cavity from public.machines order by sort;
