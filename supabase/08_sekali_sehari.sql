-- =====================================================================
-- 08_sekali_sehari.sql  |  Satu pekerjaan PM hanya boleh dikerjakan sekali per hari
-- Jalankan SETELAH 06. Aman dijalankan ulang.
--  * Database menolak catatan PM kedua untuk pekerjaan yang sama pada tanggal yang sama.
--  * Jadwal (pm_schedule) mendapat kolom: siapa yang terakhir mengerjakan dan
--    apakah sudah dikerjakan hari ini, supaya tombol Kerjakan bisa disembunyikan sampai besok.
-- =====================================================================

create or replace function public.work_orders_rules()
returns trigger language plpgsql security definer set search_path = public as $$
declare
  it        public.pm_items%rowtype;
  prev_last date;
  dup_tech  text;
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
      -- Satu pekerjaan PM hanya boleh tercatat sekali per hari
      if tg_op = 'INSERT' then
        select w.technician into dup_tech from public.work_orders w
         where w.type = 'PM' and w.pm_item_id = new.pm_item_id and w.work_date = new.work_date
         limit 1;
        if found then
          raise exception 'Pekerjaan ini sudah dikerjakan pada % oleh %. Bisa dikerjakan lagi besok.',
            to_char(new.work_date,'DD-MM-YYYY'), coalesce(dup_tech,'-');
        end if;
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

create or replace view public.pm_schedule with (security_invoker = true) as
with last_pm as (
  select distinct on (pm_item_id) pm_item_id, work_date as last_done, technician as last_tech
    from public.work_orders where type = 'PM' and pm_item_id is not null
   order by pm_item_id, work_date desc, created_at desc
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
), extra as (
  select pm_item_id, last_tech from last_pm
)
select b.*, b.due_date - public.today_wib() as days_left,
       case when not b.active then 'Nonaktif'
            when b.due_date <  public.today_wib() then 'Terlambat'
            when b.due_date =  public.today_wib() then 'Hari ini'
            when b.due_date - public.today_wib() <= b.warn_days then 'Segera'
            else 'Aman' end as status,
       e.last_tech,
       coalesce(b.last_done = public.today_wib(), false) as done_today
  from base b
  left join extra e on e.pm_item_id = b.item_id;

grant select on public.pm_schedule to authenticated;

-- Cek: pekerjaan yang sudah dikerjakan hari ini
select machine_name as mesin, item_name as pekerjaan, last_tech as oleh
  from public.pm_schedule where done_today order by 1, 2;
