-- =====================================================================
-- 03_data_contoh.sql  |  OPSIONAL, hanya untuk simulasi
-- Mengisi contoh daftar part dan daftar PM untuk ketiga mesin, ditambah riwayat
-- PM dan kerusakan. Semua bertanda is_sample = true dan bisa dihapus dengan
-- 04_hapus_data_contoh.sql. Daftar sungguhan diisi admin lewat menu Atur PM & Part.
-- =====================================================================

-- Part/komponen contoh
insert into public.components (machine_id, zone_id, name, is_sample)
select m.id, v.zone_id, v.name, true from public.machines m cross join (values
  ('load', 'Filter receiver'),
  ('load', 'Selang material'),
  ('load', 'Sensor level'),
  ('dry', 'Filter udara'),
  ('dry', 'Desiccant'),
  ('dry', 'Heater element'),
  ('dry', 'Thermocouple'),
  ('inj', 'Heater band'),
  ('inj', 'Check ring'),
  ('inj', 'Nozzle tip'),
  ('inj', 'Seal kit silinder'),
  ('clamp', 'Bushing tie bar'),
  ('clamp', 'Pin dan bushing toggle'),
  ('clamp', 'Filter lube'),
  ('clamp', 'Ejector pin'),
  ('clamp', 'Seal ejector'),
  ('clamp', 'Limit switch'),
  ('hyd', 'Filter hidrolik'),
  ('hyd', 'Kipas driver'),
  ('hyd', 'Karet kopling'),
  ('hyd', 'Gasket cooler'),
  ('hyd', 'Selang hidrolik'),
  ('cool', 'Selang'),
  ('cool', 'Flow meter'),
  ('cool', 'Strainer air'),
  ('cool', 'Heater atau pompa TCU'),
  ('vac', 'Cartridge filter vacuum'),
  ('vac', 'Bearing atau vane pompa'),
  ('vac', 'Selang vacuum')
) as v(zone_id, name)
on conflict do nothing;

-- Daftar PM contoh (pekerjaan + standar hari)
insert into public.pm_items (machine_id, zone_id, component_id, name, checklist, interval_days, warn_days, base_date, sort, is_sample)
select m.id, v.zone_id, (select c.id from public.components c where c.machine_id = m.id and c.zone_id = v.zone_id and lower(c.name) = lower(v.comp)),
       v.name, v.checklist, v.interval_days, v.warn_days, public.today_wib() - (v.interval_days * (0.35 + random() * 0.75))::int, v.sort, true
  from public.machines m cross join (values
  ('load', 'Filter receiver', 'Filter receiver loader', array['Bersihkan filter dari debu dan serbuk plastik','Cek klep discharge menutup rapat']::text[], 30, 3, 1),
  ('load', 'Selang material', 'Selang material & sambungan', array['Cek selang bocor, aus atau tertekuk','Cek ujung suction lance']::text[], 180, 14, 2),
  ('load', 'Sensor level', 'Sensor level & kontrol loader', array['Tes sensor level hopper','Cek setting waktu hisap dan buang']::text[], 180, 14, 3),
  ('dry', 'Filter udara', 'Filter udara proses & return', array['Bersihkan atau ganti filter return air','Cek tekanan diferensial filter']::text[], 30, 3, 4),
  ('dry', 'Desiccant', 'Desiccant (molecular sieve)', array['Pantau dew point, target sekitar -40 °C','Cek regenerasi berjalan bergantian']::text[], 720, 14, 5),
  ('dry', 'Heater element', 'Heater & blower dryer', array['Ukur arus heater proses dan regenerasi','Cek suara dan getaran blower']::text[], 180, 14, 6),
  ('dry', 'Thermocouple', 'Hopper dryer & thermocouple', array['Bersihkan sisa material saat ganti material','Cek insulasi dan gasket tutup']::text[], 180, 14, 7),
  ('inj', 'Heater band', 'Heater band & thermocouple barrel', array['Ukur arus tiap heater band','Cek thermocouple dan kabel','Kencangkan klem heater']::text[], 180, 14, 8),
  ('inj', 'Check ring', 'Screw & check ring', array['Ukur keausan screw dan check ring','Pantau kestabilan cushion','Purging saat ganti material']::text[], 360, 14, 9),
  ('inj', 'Nozzle tip', 'Nozzle & nozzle tip', array['Cek kebocoran di nozzle tip','Cek heater nozzle','Pastikan nozzle senter dengan sprue']::text[], 180, 14, 10),
  ('inj', 'Seal kit silinder', 'Seal silinder injeksi & carriage', array['Cek rembesan oli di silinder injeksi','Cek gerakan maju-mundur carriage']::text[], 360, 14, 11),
  ('clamp', 'Bushing tie bar', 'Tie bar & bushing', array['Bersihkan dan lumasi tie bar','Cek kekencangan tie bar nut']::text[], 30, 3, 12),
  ('clamp', 'Pin dan bushing toggle', 'Toggle, pin & bushing', array['Cek keausan pin dan bushing','Cek kesejajaran platen']::text[], 360, 14, 13),
  ('clamp', 'Filter lube', 'Pelumasan otomatis (central lube)', array['Cek level oli atau grease lube','Pastikan semua titik lube keluar']::text[], 90, 7, 14),
  ('clamp', 'Ejector pin', 'Mold (cetakan)', array['Bersihkan vent dan parting line','Lumasi guide pin dan bushing']::text[], 30, 3, 15),
  ('clamp', 'Seal ejector', 'Ejector', array['Cek stroke dan kecepatan ejector','Lumasi batang ejector']::text[], 90, 7, 16),
  ('clamp', 'Limit switch', 'Safety gate & interlock', array['Tes limit switch pintu tiap shift','Cek interlock hidrolik dan mekanik']::text[], 30, 3, 17),
  ('hyd', 'Filter hidrolik', 'Oli & filter hidrolik', array['Cek level dan suhu oli','Ganti filter saat indikator merah','Ambil sampel oli untuk analisis']::text[], 180, 14, 18),
  ('hyd', 'Kipas driver', 'Servo motor & driver', array['Cek suhu dan alarm driver servo','Bersihkan kipas dan filter panel driver','Cek kabel encoder']::text[], 360, 14, 19),
  ('hyd', 'Karet kopling', 'Pompa & kopling', array['Cek suara dan getaran pompa','Cek kondisi kopling karet']::text[], 360, 14, 20),
  ('hyd', 'Gasket cooler', 'Oil cooler', array['Bersihkan kerak di sisi air','Cek selisih suhu masuk dan keluar']::text[], 180, 14, 21),
  ('hyd', 'Selang hidrolik', 'Selang & seal hidrolik', array['Cek rembesan di selang dan fitting','Cek selang retak atau menggelembung']::text[], 360, 14, 22),
  ('cool', 'Selang', 'Selang & quick coupler mold', array['Cek kebocoran di coupler dan selang','Pastikan selang tidak tertekuk']::text[], 180, 14, 23),
  ('cool', 'Flow meter', 'Manifold & flow meter', array['Bersihkan kerak di flow meter','Cek debit tiap jalur']::text[], 90, 7, 24),
  ('cool', 'Strainer air', 'Strainer air chiller / cooling tower', array['Bersihkan strainer air','Cek suhu air masuk dan keluar','Cek kerak dan kualitas air']::text[], 90, 7, 25),
  ('cool', 'Heater atau pompa TCU', 'TCU (mold temperature controller)', array['Cek suhu aktual dengan setting','Cek kebocoran pompa TCU']::text[], 180, 14, 26),
  ('vac', 'Cartridge filter vacuum', 'Filter vacuum / cyclone', array['Kosongkan debu di cyclone','Bersihkan atau ganti cartridge filter']::text[], 30, 3, 27),
  ('vac', 'Bearing atau vane pompa', 'Pompa vacuum / blower', array['Cek suara, getaran dan suhu','Cek oli pompa bila tipe oli']::text[], 360, 14, 28),
  ('vac', 'Selang vacuum', 'Selang vacuum & valve', array['Cek kebocoran di selang dan klem','Tes solenoid valve']::text[], 180, 14, 29)
) as v(zone_id, comp, name, checklist, interval_days, warn_days, sort);

-- Riwayat PM contoh (dengan selisih lebih awal / terlambat)
do $$
declare s record; d date;
begin
  for s in select * from public.pm_items where is_sample and interval_days <= 90 order by id loop
    if random() < 0.6 then
      d := public.today_wib() - floor(random() * s.interval_days * 0.85)::int;
      update public.pm_items set base_date = d - s.interval_days + (floor(random() * 11) - 5)::int where id = s.id;
      insert into public.work_orders (type, machine_id, pm_item_id, work_date, technician, result,
             downtime_min, photo_before, photo_after, is_sample)
      values ('PM', s.machine_id, s.id, d, (array['Budi','Agus','Rudi','Dewi'])[1 + floor(random()*4)::int],
             'OK', 15 * (1 + floor(random()*4)::int), 'contoh/before.jpg', 'contoh/after.jpg', true);
    end if;
  end loop;
end $$;

-- Kerusakan contoh
insert into public.work_orders (type, machine_id, zone_id, component_id, work_date, technician, priority,
       symptom, action, spare_part, status, downtime_min, is_sample)
select 'CM', v.mid, v.zid, (select c.id from public.components c where c.machine_id = v.mid and c.zone_id = v.zid and c.name = v.comp),
       public.today_wib() - v.ago, v.tech, v.prio, v.symptom, v.action, v.spare, v.status, v.down, true
  from (values
   ('hy300','inj','Heater band',21,'Budi','Tinggi','Zona 3 barrel tidak naik suhu','Ganti heater band zona 3','Heater band','Selesai',150),
   ('hy300','load','Filter receiver',9,'Agus','Sedang','Hopper sering kosong','Ganti filter receiver','Filter receiver','Selesai',45),
   ('hy300','clamp','Seal ejector',2,'Rudi','Sedang','Ejector macet',null,null,'Tunggu sparepart',90),
   ('hy400e','clamp','Ejector pin',15,'Dewi','Rendah','Flash di parting line','Bersihkan vent dan parting line',null,'Selesai',60),
   ('hy400e','hyd','Gasket cooler',6,'Budi','Tinggi','Suhu oli 58 °C','Bersihkan oil cooler',null,'Selesai',120),
   ('hy400e','dry','Filter udara',1,'Agus','Sedang','Dew point naik ke -20 °C',null,null,'Open',0),
   ('h400e','cool','Flow meter',12,'Rudi','Sedang','Debit air jalur 2 turun','Bersihkan flow meter',null,'Selesai',40),
   ('h400e','vac','Bearing atau vane pompa',4,'Dewi','Rendah','Pompa vacuum berisik',null,null,'Dikerjakan',30)
  ) as v(mid, zid, comp, ago, tech, prio, symptom, action, spare, status, down);

select (select count(*) from public.components where is_sample) as part_contoh,
       (select count(*) from public.pm_items where is_sample) as pm_contoh,
       (select count(*) from public.work_orders where is_sample) as riwayat_contoh;
