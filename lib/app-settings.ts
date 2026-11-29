/**
 * scope "shared": nilai bisnis yang dipakai fungsi database (garansi, alert stok); satu nilai
 *   untuk semua toko yang berbagi database.
 * scope "store": kontak & link katalog milik satu toko; disimpan dengan prefix toko
 *   (mis. `vision_store_whatsapp_number`), lihat `toStorageKey`.
 */
export const APP_SETTINGS = [
  { key: "default_warranty_unit_days", label: "Garansi Unit (hari)", kind: "number", scope: "shared" },
  { key: "default_warranty_service_days", label: "Garansi Servis (hari)", kind: "number", scope: "shared" },
  { key: "replacement_grace_days", label: "Masa Minimum Garansi Pengganti (hari)", kind: "number", scope: "shared" },
  { key: "stock_aging_alert_days", label: "Alert Stok Menua (hari)", kind: "number", scope: "shared" },
  { key: "store_whatsapp_number", label: "Nomor WhatsApp Toko", kind: "text", scope: "store" },
  { key: "store_google_maps_url", label: "URL Google Maps Toko", kind: "url", scope: "store" },
  { key: "store_instagram_url", label: "URL Instagram Toko", kind: "url", scope: "store" },
  { key: "store_tiktok_url", label: "URL TikTok Toko", kind: "url", scope: "store" },
] as const;

export const allowedKeys: readonly string[] = APP_SETTINGS.map((s) => s.key);

export const numericKeys: readonly string[] = APP_SETTINGS.filter((s) => s.kind === "number").map((s) => s.key);

/** Public links shown on the catalog; must be HTTPS (empty = hidden). */
export const urlKeys: readonly string[] = APP_SETTINGS.filter((s) => s.kind === "url").map((s) => s.key);

/** Keys stored per store (prefixed), as opposed to shared business settings. */
export const storeScopedKeys: readonly string[] = APP_SETTINGS.filter((s) => s.scope === "store").map((s) => s.key);

/** Row key in `app_settings` for a contract key, given the active store's prefix ("" for Optimus). */
export function toStorageKey(key: string, storePrefix: string): string {
  return storeScopedKeys.includes(key) ? `${storePrefix}${key}` : key;
}

export const urlPlaceholders: Readonly<Record<string, string>> = {
  store_google_maps_url: "https://maps.app.goo.gl/...",
  store_instagram_url: "https://www.instagram.com/...",
  store_tiktok_url: "https://www.tiktok.com/@...",
};

export const settingLabels = Object.fromEntries(
  APP_SETTINGS.map((s) => [s.key, s.label]),
);
