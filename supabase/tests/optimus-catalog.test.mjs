// Test fondasi database Optimus (Fase Katalog).
// Menjalankan semua file di supabase/migrations secara berurutan di PGlite,
// lalu menguji alur: unit dibuat -> naik status -> tampil di katalog publik,
// pembatasan role, analitik katalog, dan delist.
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";

const migrationsDir = new URL("../migrations/", import.meta.url);
const db = new PGlite();

await db.exec(`
  create role anon;
  create role authenticated;
  create role service_role;
  create schema auth;
  create function auth.jwt() returns jsonb language sql stable as $$
    select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb
  $$;
  create function auth.uid() returns uuid language sql stable as $$
    select nullif(auth.jwt() ->> 'sub', '')::uuid
  $$;
  create table auth.users (id uuid primary key, email text, raw_app_meta_data jsonb);
  grant usage on schema auth to authenticated, anon;
  grant execute on function auth.jwt(), auth.uid() to authenticated, anon;
  create schema storage;
  create table storage.buckets (id text primary key, name text, public boolean, file_size_limit bigint, allowed_mime_types text[]);
  create table storage.objects (id uuid primary key default gen_random_uuid(), bucket_id text, name text, owner uuid);
  create function storage.foldername(name text) returns text[] language sql as $$ select string_to_array(name, '/') $$;
  alter table storage.objects enable row level security;
`);

const files = (await readdir(migrationsDir)).filter((f) => f.endsWith(".sql")).sort();
for (const file of files) {
  await db.exec(await readFile(new URL(file, migrationsDir), "utf8"));
}

const ownerId = "11111111-1111-1111-1111-111111111111";
const adminId = "22222222-2222-2222-2222-222222222222";
await db.exec(`insert into auth.users (id, email) values ('${ownerId}', 'owner@test'), ('${adminId}', 'admin@test')`);
await db.exec("grant usage on schema public to anon, authenticated");

async function as(role, userId, fn) {
  const claims = role === "anon" ? {} : { sub: userId, role: "authenticated", app_metadata: { role } };
  await db.exec(`select set_config('request.jwt.claims', '${JSON.stringify(claims)}', false)`);
  await db.exec(`set role ${role === "anon" ? "anon" : "authenticated"}`);
  try {
    return await fn();
  } finally {
    await db.exec("reset role");
  }
}

async function rejects(promise, pattern, message) {
  await assert.rejects(promise, pattern, message);
}

// 1. Owner membuat unit -> ID memakai prefix OPT-
const created = await as("owner", ownerId, () =>
  db.query(
    "select * from public.create_unit('Asus', 'Vivobook 14', 'SN-001', 'i3-1115G4 / 8GB / SSD 512GB', 'A', 'Normal', 'Supplier', 4000000, date '2026-11-28')",
  ),
);
const unitId = created.rows[0].id_unit;
assert.equal(unitId, "OPT-ASUS-2611-001", "ID unit memakai format OPT-BRAND-YYMM-URUT");

// 2. Riwayat spek awal tercatat otomatis
const history = await db.query("select count(*)::int as n from public.unit_spec_history where id_unit = $1", [unitId]);
assert.equal(history.rows[0].n, 1, "snapshot spek awal dibuat");

// 3. Unit belum Listed -> tidak muncul di katalog
let catalog = await as("anon", null, () => db.query("select * from public.get_catalog_units()"));
assert.equal(catalog.rows.length, 0, "unit Masuk belum tampil di katalog");

// 4. Naik status sampai Listed (harga wajib saat Listed)
await as("admin", adminId, async () => {
  await db.query("select public.advance_unit_status($1, null)", [unitId]); // Masuk -> QC
  await db.query("select public.advance_unit_status($1, null)", [unitId]); // QC -> Ready
  await rejects(
    db.query("select public.advance_unit_status($1, null)", [unitId]),
    /Harga listing wajib/,
    "Listed tanpa harga ditolak",
  );
  await db.query("select public.advance_unit_status($1, 4750000)", [unitId]); // Ready -> Listed
});

// 5. Katalog publik menampilkan unit tanpa kolom sensitif
catalog = await as("anon", null, () => db.query("select * from public.get_catalog_units()"));
assert.equal(catalog.rows.length, 1, "unit Listed tampil di katalog");
assert.equal(Number(catalog.rows[0].harga_listing), 4750000);
for (const secret of ["modal_awal", "total_modal", "serial_number", "sumber_beli"]) {
  assert.ok(!(secret in catalog.rows[0]), `kolom ${secret} tidak terekspos di katalog`);
}
const detail = await as("anon", null, () => db.query("select * from public.get_catalog_unit($1)", [unitId]));
assert.equal(detail.rows[0].status, "Listed");

// 6. Pengunjung anonim tidak bisa membaca tabel units langsung
await rejects(
  as("anon", null, () => db.query("select * from public.units")),
  /permission denied/,
  "anon tidak boleh select units",
);

// 7. Pengaturan toko: owner boleh ubah, admin tidak; publik hanya key tertentu
await as("owner", ownerId, () =>
  db.query("update public.app_settings set value = '6281200000000' where key = 'store_whatsapp_number'"),
);
const adminUpdate = await as("admin", adminId, () =>
  db.query("update public.app_settings set value = 'x' where key = 'store_whatsapp_number' returning key"),
);
assert.equal(adminUpdate.rows.length, 0, "admin tidak dapat mengubah app_settings");
const wa = await as("anon", null, () => db.query("select public.get_store_whatsapp_number() as wa"));
assert.equal(wa.rows[0].wa, "6281200000000");
const hidden = await as("anon", null, () => db.query("select public.get_store_setting('stock_aging_alert_days') as v"));
assert.equal(hidden.rows[0].v, null, "key internal tidak bisa dibaca publik");

// 8. Analitik katalog anonim
const recorded = await as("anon", null, () =>
  db.query("select public.record_catalog_event('detail_view', gen_random_uuid(), $1, null) as ok", [unitId]),
);
assert.equal(recorded.rows[0].ok, true, "event detail_view tercatat");

// 9. Audit log hanya bisa dibaca owner
await as("owner", ownerId, () =>
  db.query("select public.log_admin_action('update_app_setting', 'store_whatsapp_number', '{}'::jsonb)"),
);
const ownerLogs = await as("owner", ownerId, () => db.query("select count(*)::int as n from public.admin_actions_log"));
assert.equal(ownerLogs.rows[0].n, 1);
const adminLogs = await as("admin", adminId, () => db.query("select count(*)::int as n from public.admin_actions_log"));
assert.equal(adminLogs.rows[0].n, 0, "admin tidak dapat membaca audit log");

// 10. Delist menyembunyikan unit dari katalog, reaktivasi mengembalikan ke Ready
await as("admin", adminId, () => db.query("select public.delist_unit($1, 'LCD pecah', 'rusak')", [unitId]));
catalog = await as("anon", null, () => db.query("select * from public.get_catalog_units()"));
assert.equal(catalog.rows.length, 0, "unit delist hilang dari katalog");
await as("owner", ownerId, () => db.query("select public.reactivate_unit($1, null)", [unitId]));
const reactivated = await db.query("select status from public.units where id_unit = $1", [unitId]);
assert.equal(reactivated.rows[0].status, "Ready");

console.log("optimus-catalog: semua test lulus");
