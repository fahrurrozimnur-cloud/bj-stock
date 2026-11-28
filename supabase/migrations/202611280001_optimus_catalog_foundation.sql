-- ============================================================
-- Optimus Computindo — fondasi database Fase Katalog
--
-- Repo BJ Stock asal memiliki 4 migration yang terpotong (penjualan,
-- garansi, servis, keuangan). Modul-modul itu diarsipkan di
-- supabase/migrations-bj-archive/ dan BELUM dipakai.
--
-- Migration ini mengambil bagian yang dibutuhkan katalog & stok unit dari
-- migration asal yang masih utuh, tanpa ketergantungan ke tabel
-- penjualan/keuangan:
--   1. app_settings (+ seed key yang dipakai lib/app-settings.ts)
--   2. admin_actions_log, is_owner(), require_owner(), log_admin_action()
--      (dari 202607120010_fase8_owner)
--   3. RLS role owner untuk units/bank_stock/customers/upgrade_log
--      (dari 202607120011_owner_rls_patch bagian 1)
--   4. unit_spec_history + trigger snapshot (dari 202607120009)
--   5. Status Delisted + delist_unit/reactivate_unit (dari 202607110007,
--      tanpa jurnal keuangan & cek servis)
--   6. RPC katalog publik (dari 202607130013, 202607130014, 202607160001)
-- ============================================================

-- ------------------------------------------------------------
-- 1. app_settings
-- ------------------------------------------------------------
create table public.app_settings (
  key text primary key,
  value text not null,
  updated_at timestamptz not null default now()
);

insert into public.app_settings (key, value) values
  ('default_warranty_unit_days', '30'),
  ('default_warranty_service_days', '7'),
  ('replacement_grace_days', '7'),
  ('stock_aging_alert_days', '90'),
  ('store_whatsapp_number', ''),
  ('store_google_maps_url', '')
on conflict (key) do nothing;

alter table public.app_settings enable row level security;
grant select, insert, update, delete on public.app_settings to authenticated;

create policy "admin and owner read app settings"
on public.app_settings for select to authenticated
using (public.current_user_role() in ('admin', 'owner'));

create policy "owner manage app settings"
on public.app_settings for all to authenticated
using (public.current_user_role() = 'owner')
with check (public.current_user_role() = 'owner');

-- ------------------------------------------------------------
-- 2. Audit log & gate Owner
-- ------------------------------------------------------------
create table public.admin_actions_log (
  id_log uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  user_role text not null,
  aksi text not null check (aksi in (
    'create_account', 'deactivate_account', 'reactivate_account',
    'update_app_setting', 'finance_reversal', 'process_return',
    'edit_unit_identity'
  )),
  target text,
  detail jsonb,
  created_at timestamptz not null default now()
);

create index idx_admin_actions_log_aksi on public.admin_actions_log(aksi);
create index idx_admin_actions_log_user_id on public.admin_actions_log(user_id);
create index idx_admin_actions_log_created_at on public.admin_actions_log(created_at desc);

alter table public.admin_actions_log enable row level security;

create or replace function public.is_owner()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select auth.jwt() -> 'app_metadata' ->> 'role' = 'owner';
$$;

create policy "owner can read admin actions log"
on public.admin_actions_log for select to authenticated
using (public.is_owner());

grant select on public.admin_actions_log to authenticated;

create or replace function public.require_owner()
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.jwt() -> 'app_metadata' ->> 'role' is distinct from 'owner' then
    raise exception 'Aksi ini hanya dapat dilakukan oleh Owner.';
  end if;
end;
$$;

create or replace function public.log_admin_action(
  p_aksi text,
  p_target text default null,
  p_detail jsonb default null
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.admin_actions_log (user_id, user_role, aksi, target, detail)
  values (
    auth.uid(),
    coalesce(auth.jwt() -> 'app_metadata' ->> 'role', 'unknown'),
    p_aksi, p_target, p_detail
  );
end;
$$;

revoke all on function public.require_owner() from public;
revoke all on function public.is_owner() from public;
revoke all on function public.log_admin_action(text, text, jsonb) from public;
grant execute on function public.require_owner() to authenticated;
grant execute on function public.is_owner() to authenticated;
-- Kode aplikasi memanggil log_admin_action dari route server dengan sesi user.
grant execute on function public.log_admin_action(text, text, jsonb) to authenticated;

-- ------------------------------------------------------------
-- 3. RLS: owner adalah superset admin
-- ------------------------------------------------------------
drop policy if exists "authenticated users read units" on public.units;
create policy "authenticated users read units"
on public.units for select to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'));

drop policy if exists "admins manage units" on public.units;
create policy "admins manage units"
on public.units for all to authenticated
using (public.current_user_role() in ('admin', 'owner'))
with check (public.current_user_role() in ('admin', 'owner'));

drop policy if exists "authenticated users read bank stock" on public.bank_stock;
create policy "authenticated users read bank stock"
on public.bank_stock for select to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'));

drop policy if exists "admins manage bank stock" on public.bank_stock;
create policy "admins manage bank stock"
on public.bank_stock for all to authenticated
using (public.current_user_role() in ('admin', 'owner'))
with check (public.current_user_role() in ('admin', 'owner'));

drop policy if exists "authenticated users read customers" on public.customers;
create policy "authenticated users read customers"
on public.customers for select to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'));

drop policy if exists "admins manage customers" on public.customers;
create policy "admins manage customers"
on public.customers for all to authenticated
using (public.current_user_role() in ('admin', 'owner'))
with check (public.current_user_role() in ('admin', 'owner'));

drop policy if exists "authenticated users read upgrade logs" on public.upgrade_log;
create policy "authenticated users read upgrade logs"
on public.upgrade_log for select to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'));

drop policy if exists "authenticated users manage upgrade logs" on public.upgrade_log;
create policy "authenticated users manage upgrade logs"
on public.upgrade_log for all to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'))
with check (public.current_user_role() in ('admin', 'teknisi', 'owner'));

-- ------------------------------------------------------------
-- 4. Riwayat spesifikasi unit
-- ------------------------------------------------------------
create table public.unit_spec_history (
  id_history uuid primary key default gen_random_uuid(),
  id_unit text not null references public.units(id_unit) on delete cascade,
  spek_saat_ini text,
  kondisi_fisik text check (kondisi_fisik in ('A','B','C')),
  kondisi_fungsi text,
  changed_by uuid references auth.users(id),
  changed_at timestamptz not null default now(),
  catatan text
);

create index unit_spec_history_id_unit_idx on public.unit_spec_history(id_unit);
create index unit_spec_history_changed_at_idx on public.unit_spec_history(changed_at desc);

alter table public.unit_spec_history enable row level security;
grant select on public.unit_spec_history to authenticated;

create policy "authenticated users read unit spec history"
on public.unit_spec_history for select to authenticated
using (public.current_user_role() in ('admin', 'teknisi', 'owner'));

create or replace function public.snapshot_unit_spec()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user uuid;
begin
  v_user := auth.uid();

  if TG_OP = 'INSERT' then
    insert into public.unit_spec_history (id_unit, spek_saat_ini, kondisi_fisik, kondisi_fungsi, changed_by, catatan)
    values (new.id_unit, new.spek_saat_ini, new.kondisi_fisik, new.kondisi_fungsi, v_user, 'Spek awal saat unit dibuat');
    return new;
  end if;

  if new.spek_saat_ini is distinct from old.spek_saat_ini
     or new.kondisi_fisik is distinct from old.kondisi_fisik
     or new.kondisi_fungsi is distinct from old.kondisi_fungsi
  then
    insert into public.unit_spec_history (id_unit, spek_saat_ini, kondisi_fisik, kondisi_fungsi, changed_by)
    values (new.id_unit, new.spek_saat_ini, new.kondisi_fisik, new.kondisi_fungsi, v_user);
  end if;

  return new;
end;
$$;

revoke all on function public.snapshot_unit_spec() from public;

create trigger trg_unit_spec_after_insert
after insert on public.units
for each row execute function public.snapshot_unit_spec();

create trigger trg_unit_spec_after_update
after update of spek_saat_ini, kondisi_fisik, kondisi_fungsi on public.units
for each row execute function public.snapshot_unit_spec();

insert into public.unit_spec_history (id_unit, spek_saat_ini, kondisi_fisik, kondisi_fungsi, catatan)
select id_unit, spek_saat_ini, kondisi_fisik, kondisi_fungsi, 'Backfill spek saat migration'
from public.units;

-- ------------------------------------------------------------
-- 5. Delist & reaktivasi unit (FSD F-STK-04), tanpa modul servis/keuangan
--    Unit tidak pernah dihapus: status menjadi 'Delisted' + alasan dicatat.
--    Saat modul keuangan ditambahkan, jurnal reversal ditambahkan di sini.
-- ------------------------------------------------------------
alter table public.units drop constraint units_status_check;
alter table public.units
  add constraint units_status_check
  check (status in ('Masuk', 'QC', 'Ready', 'Listed', 'Terjual', 'Selesai', 'Delisted'));

alter table public.units
  add column delist_jenis text check (delist_jenis in ('rusak', 'retur_supplier', 'salah_input', 'hilang')),
  add column delist_alasan text,
  add column delist_tanggal date;

create or replace function public.enforce_unit_status_transition()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.status = old.status then
    new.updated_at := now();
    return new;
  end if;

  if (old.status = 'Masuk' and new.status = 'QC')
    or (old.status = 'QC' and new.status = 'Ready')
    or (old.status = 'Ready' and new.status = 'Listed')
    or (old.status in ('Ready', 'Listed') and new.status = 'Delisted'
      and current_setting('app.delist_flow', true) = 'on')
    or (old.status = 'Delisted' and new.status = 'Ready'
      and current_setting('app.reactivate_flow', true) = 'on')
  then
    new.updated_at := now();
    return new;
  end if;

  raise exception 'Transisi status unit dari % ke % tidak diizinkan', old.status, new.status;
end;
$$;

create or replace function public.delist_unit(
  p_id_unit text,
  p_alasan text,
  p_jenis text
)
returns public.units
language plpgsql
security definer
set search_path = ''
as $$
declare
  unit_record public.units;
begin
  if public.current_user_role() is null or public.current_user_role() not in ('admin', 'owner') then
    raise exception 'Hanya admin dan owner yang dapat delist unit';
  end if;
  if nullif(btrim(p_alasan), '') is null then
    raise exception 'Alasan delist wajib diisi';
  end if;
  if p_jenis not in ('rusak', 'retur_supplier', 'salah_input', 'hilang') then
    raise exception 'Jenis delist tidak valid';
  end if;

  select * into unit_record
  from public.units
  where id_unit = p_id_unit
  for update;

  if not found then
    raise exception using errcode = 'P0002', message = 'Unit tidak ditemukan';
  end if;
  if unit_record.status not in ('Ready', 'Listed') then
    raise exception 'Hanya unit berstatus Ready atau Listed yang dapat delist';
  end if;

  perform set_config('app.delist_flow', 'on', true);
  update public.units
  set status = 'Delisted',
      delist_jenis = p_jenis,
      delist_alasan = btrim(p_alasan),
      delist_tanggal = current_date
  where id_unit = p_id_unit
  returning * into unit_record;
  perform set_config('app.delist_flow', 'off', true);

  return unit_record;
end;
$$;

create or replace function public.reactivate_unit(
  p_id_unit text,
  p_catatan text default null
)
returns public.units
language plpgsql
security definer
set search_path = ''
as $$
declare
  unit_record public.units;
begin
  if public.current_user_role() is null or public.current_user_role() not in ('admin', 'owner') then
    raise exception 'Hanya admin dan owner yang dapat reaktivasi unit';
  end if;

  select * into unit_record
  from public.units
  where id_unit = p_id_unit
  for update;

  if not found then
    raise exception using errcode = 'P0002', message = 'Unit tidak ditemukan';
  end if;
  if unit_record.status <> 'Delisted' then
    raise exception 'Hanya unit berstatus Delisted yang dapat diaktifkan kembali';
  end if;

  perform set_config('app.reactivate_flow', 'on', true);
  update public.units
  set status = 'Ready',
      delist_jenis = null,
      delist_alasan = null,
      delist_tanggal = null
  where id_unit = p_id_unit
  returning * into unit_record;
  perform set_config('app.reactivate_flow', 'off', true);

  return unit_record;
end;
$$;

revoke all on function public.delist_unit(text, text, text) from public;
revoke all on function public.reactivate_unit(text, text) from public;
grant execute on function public.delist_unit(text, text, text) to authenticated;
grant execute on function public.reactivate_unit(text, text) to authenticated;

-- ------------------------------------------------------------
-- 6. RPC katalog publik (hanya kolom aman: tanpa modal/serial number)
-- ------------------------------------------------------------
create function public.get_catalog_units()
returns table (
  id_unit text,
  brand text,
  model text,
  spek_saat_ini text,
  kondisi_fungsi text,
  harga_listing numeric,
  foto_url text[],
  updated_at timestamptz
)
language sql
security definer
stable
set search_path = ''
as $$
  select
    u.id_unit,
    u.brand,
    u.model,
    u.spek_saat_ini,
    u.kondisi_fungsi,
    u.harga_listing,
    u.foto_url,
    u.updated_at
  from public.units u
  where u.status = 'Listed' and u.harga_listing is not null
  order by u.updated_at desc, u.id_unit;
$$;

create function public.get_catalog_unit(p_id_unit text)
returns table (
  id_unit text,
  brand text,
  model text,
  spek_saat_ini text,
  kondisi_fungsi text,
  harga_listing numeric,
  foto_url text[],
  status text,
  tanggal_masuk date
)
language sql
security definer
stable
set search_path = ''
as $$
  select
    u.id_unit,
    u.brand,
    u.model,
    u.spek_saat_ini,
    u.kondisi_fungsi,
    u.harga_listing,
    u.foto_url,
    u.status,
    u.tanggal_masuk
  from public.units u
  where u.id_unit = p_id_unit;
$$;

create function public.get_store_whatsapp_number()
returns text
language sql
security definer
stable
set search_path = ''
as $$
  select value from public.app_settings where key = 'store_whatsapp_number';
$$;

-- Hanya key yang memang untuk tampilan publik yang boleh dibaca anonim.
create function public.get_store_setting(p_key text)
returns text
language sql
security definer
stable
set search_path = ''
as $$
  select value from public.app_settings
  where key = p_key
    and key in (
      'store_whatsapp_number', 'store_google_maps_url',
      'default_warranty_unit_days', 'default_warranty_service_days'
    );
$$;

grant execute on function public.get_catalog_units() to anon, authenticated;
grant execute on function public.get_catalog_unit(text) to anon, authenticated;
grant execute on function public.get_store_whatsapp_number() to anon, authenticated;
grant execute on function public.get_store_setting(text) to anon, authenticated;
