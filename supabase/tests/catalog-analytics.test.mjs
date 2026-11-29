import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { PGlite } from "@electric-sql/pglite";

const db = new PGlite();
const migration = await readFile(
  new URL("../migrations/202607140015_fase9_1_catalog_analytics.sql", import.meta.url),
  "utf8",
);

await db.exec(`
  create schema auth;
  create role anon;
  create role authenticated;
  create function auth.jwt() returns jsonb language sql stable as $$
    select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb
  $$;
  create function public.current_user_role() returns text language sql stable as $$
    select auth.jwt() -> 'app_metadata' ->> 'role'
  $$;
  create table public.units (
    id_unit text primary key,
    brand text not null,
    model text,
    status text not null
  );
  insert into public.units values ('BJ-HP-2607-001', 'HP', 'EliteBook', 'Listed');
`);
await db.exec(migration);
await db.exec(`
  create role app_user;
  grant authenticated to app_user;
  set role app_user;
  select set_config('request.jwt.claims', '{}', false);
`);

const visitor = "11111111-1111-4111-8111-111111111111";
const staff = "22222222-2222-4222-8222-222222222222";
await db.query("select public.record_catalog_event('catalog_view', $1, null)", [visitor]);
await db.query("select public.record_catalog_event('detail_view', $1, $2)", [visitor, "BJ-HP-2607-001"]);
await db.query("select public.record_catalog_event('whatsapp_click', $1, $2)", [visitor, "BJ-HP-2607-001"]);
const duplicate = await db.query("select public.record_catalog_event('detail_view', $1, $2) as inserted", [visitor, "BJ-HP-2607-001"]);
assert.equal(duplicate.rows[0].inserted, false);

await assert.rejects(
  () => db.query("select public.record_catalog_event('invalid', $1, null)", [visitor]),
  /Jenis event katalog tidak valid/,
);

await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"owner"}}', false);`);
await db.query("select public.record_catalog_event('detail_view', $1, $2)", [staff, "BJ-HP-2607-001"]);
const analytics = await db.query("select * from public.get_catalog_analytics(30)");
assert.deepEqual(analytics.rows[0], {
  unique_visitors: 1,
  detail_views: 1,
  whatsapp_clicks: 1,
  conversion_rate: "100.0",
  top_units: [{ id_unit: "BJ-HP-2607-001", brand: "HP", model: "EliteBook", detail_views: 1 }],
});

await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"teknisi"}}', false);`);
await assert.rejects(
  () => db.query("select * from public.get_catalog_analytics(7)"),
  /Hanya admin dan owner/,
);

await db.exec("reset role;");
await db.exec("select set_config('request.jwt.claims', '{}', false);");
const internal = await db.query("select is_internal from public.catalog_events where session_id = $1", [staff]);
assert.equal(internal.rows[0].is_internal, true);

// --- Fase 9.14: share analytics ---
// Requires migration 202607160002_fase9_14_report_exports.sql (adds share_click event type,
// share_clicks count, updates check constraint and analytics function).

const reportMigrationUrl = new URL("../migrations/202607160002_fase9_14_report_exports.sql", import.meta.url);
assert.ok(
  existsSync(fileURLToPath(reportMigrationUrl)),
  "Fase 9.14 migration 202607160002 must exist — adds share_click type and share_clicks to analytics",
);
const reportMigration = await readFile(reportMigrationUrl, "utf8");
await db.exec(reportMigration);

// share_click must be accepted, same-day duplicate returns false, non-Listed unit rejected
{
  const r = await db.query(
    "select public.record_catalog_event('share_click', $1, $2) as ok",
    [visitor, "BJ-HP-2607-001"],
  );
  assert.equal(r.rows[0].ok, true);
}
{
  const r = await db.query(
    "select public.record_catalog_event('share_click', $1, $2) as inserted",
    [visitor, "BJ-HP-2607-001"],
  );
  assert.equal(r.rows[0].inserted, false);
}
await assert.rejects(
  () => db.query("select public.record_catalog_event('share_click', $1, 'NONEXISTENT')", [visitor]),
  /Unit katalog tidak tersedia/,
);
// Also reject non-Listed target
await db.exec(`insert into public.units (id_unit, brand, status) values ('BJ-TEST-RM-001', 'Test', 'QC')`);
await assert.rejects(
  () => db.query("select public.record_catalog_event('share_click', $1, 'BJ-TEST-RM-001')", [visitor]),
  /Unit katalog tidak tersedia/,
);

// Internal staff (owner) share_click recorded
await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"owner"}}', false);`);
{
  const r = await db.query(
    "select public.record_catalog_event('share_click', $1, $2) as ok",
    [staff, "BJ-HP-2607-001"],
  );
  assert.equal(r.rows[0].ok, true);
}

// share_clicks in analytics; WhatsApp conversion unchanged
{
  const analytics = await db.query("select * from public.get_catalog_analytics(30)");
  assert.equal(analytics.rows[0].share_clicks, 1);
  assert.equal(analytics.rows[0].whatsapp_clicks, 1);
  assert.equal(analytics.rows[0].conversion_rate, "100.0");
}

// --- Traffic source (202607230001) ---
const trafficMigrationUrl = new URL(
  "../migrations/202607230001_catalog_traffic_source.sql",
  import.meta.url,
);
assert.ok(existsSync(fileURLToPath(trafficMigrationUrl)), "traffic source migration must exist");
await db.exec(await readFile(trafficMigrationUrl, "utf8"));

// 3-param overload must coexist with 4-param overload (no drop)
await db.exec(`select set_config('request.jwt.claims', '{}', false);`);
const coexists = await db.query(
  "select public.record_catalog_event('catalog_view', $1, null) as ok",
  ["55555555-5555-4555-8555-555555555555"],
);
assert.equal(coexists.rows[0].ok, true);

await db.exec(`select set_config('request.jwt.claims', '{}', false);`);
const visitor2 = "33333333-3333-4333-8333-333333333333";
await db.query(
  "select public.record_catalog_event('catalog_view', $1, null, $2)",
  [visitor2, "utm:instagram-story"],
);
await db.query(
  "select public.record_catalog_event('detail_view', $1, $2, $3)",
  [visitor2, "BJ-HP-2607-001", "utm:instagram-story"],
);
await db.query(
  "select public.record_catalog_event('whatsapp_click', $1, $2, $3)",
  [visitor2, "BJ-HP-2607-001", "utm:instagram-story"],
);

// invalid source chars stripped / rejected to null path still records event
await db.query(
  "select public.record_catalog_event('catalog_view', $1, null, $2)",
  ["44444444-4444-4444-8444-444444444444", "!!!"],
);

await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"owner"}}', false);`);
{
  const analytics = await db.query("select * from public.get_catalog_analytics(30)");
  assert.ok(Array.isArray(analytics.rows[0].top_sources));
  const sources = analytics.rows[0].top_sources;
  const ig = sources.find((s) => s.source === "utm:instagram-story");
  assert.ok(ig, "expected utm:instagram-story in top_sources");
  assert.equal(ig.visitors, 1);
  assert.equal(ig.whatsapp_clicks, 1);
}

// --- Per-store analytics (202611290001): Optimus & Vision share one database ---
const storeMigrationUrl = new URL("../migrations/202611290001_catalog_events_store.sql", import.meta.url);
assert.ok(existsSync(fileURLToPath(storeMigrationUrl)), "store analytics migration must exist");
await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"owner"}}', false);`);
const optimusBefore = (await db.query("select * from public.get_catalog_analytics(30)")).rows[0];
await db.exec(await readFile(storeMigrationUrl, "utf8"));

// Existing rows become Optimus; legacy callers (p_days only) see exactly the same numbers.
{
  const legacy = (await db.query("select * from public.get_catalog_analytics(30)")).rows[0];
  assert.deepEqual(legacy, optimusBefore);
  const stores = await db.query("select distinct store from public.catalog_events");
  assert.deepEqual(stores.rows, [{ store: "optimus" }]);
}

await db.exec(`select set_config('request.jwt.claims', '{}', false);`);
const visionVisitor = "66666666-6666-4666-8666-666666666666";
// 4 named-equivalent args (old Optimus deployment) still record, as Optimus.
await db.query(
  "select public.record_catalog_event('catalog_view', $1, null, $2)",
  ["77777777-7777-4777-8777-777777777777", "google"],
);
// Legacy 3-arg overload still works too.
await db.query("select public.record_catalog_event('catalog_view', $1, null)", ["88888888-8888-4888-8888-888888888888"]);
// Vision website tags its events.
await db.query("select public.record_catalog_event('catalog_view', $1, null, $2, 'vision')", [visionVisitor, "instagram"]);
await db.query("select public.record_catalog_event('detail_view', $1, $2, $3, 'vision')", [visionVisitor, "BJ-HP-2607-001", "instagram"]);
await db.query("select public.record_catalog_event('whatsapp_click', $1, $2, $3, 'vision')", [visionVisitor, "BJ-HP-2607-001", "instagram"]);
await assert.rejects(
  () => db.query("select public.record_catalog_event('catalog_view', $1, null, null, 'lainnya')", [visionVisitor]),
  /Toko katalog tidak valid/,
);
await assert.rejects(
  () => db.query("insert into public.catalog_events (event_type, session_id, is_internal, store) values ('catalog_view', $1, false, 'x')", [visionVisitor]),
  /catalog_events_store_check/,
);

await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"owner"}}', false);`);
{
  const vision = (await db.query("select * from public.get_catalog_analytics(30, 'vision')")).rows[0];
  assert.equal(vision.unique_visitors, 1);
  assert.equal(vision.detail_views, 1);
  assert.equal(vision.whatsapp_clicks, 1);
  assert.equal(vision.conversion_rate, "100.0");
  assert.deepEqual(vision.top_sources.map((s) => s.source), ["instagram"]);

  const optimus = (await db.query("select * from public.get_catalog_analytics(30, 'optimus')")).rows[0];
  // Optimus gains only the two new Optimus visitors; Vision traffic is not mixed in.
  assert.equal(optimus.unique_visitors, optimusBefore.unique_visitors + 2);
  assert.equal(optimus.detail_views, optimusBefore.detail_views);
  assert.equal(optimus.whatsapp_clicks, optimusBefore.whatsapp_clicks);
  assert.ok(!optimus.top_sources.some((s) => s.source === "instagram"));

  const defaulted = (await db.query("select * from public.get_catalog_analytics(30)")).rows[0];
  assert.deepEqual(defaulted, optimus);

  await assert.rejects(
    () => db.query("select * from public.get_catalog_analytics(30, 'lainnya')"),
    /Toko analytics tidak valid/,
  );
}
await db.exec(`select set_config('request.jwt.claims', '{"app_metadata":{"role":"teknisi"}}', false);`);
await assert.rejects(
  () => db.query("select * from public.get_catalog_analytics(7, 'vision')"),
  /Hanya admin dan owner/,
);

await db.close();
console.log("catalog analytics migration tests passed");
