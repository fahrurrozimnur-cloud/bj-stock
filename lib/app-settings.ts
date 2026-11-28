export const APP_SETTINGS = [
  { key: "default_warranty_unit_days", label: "Garansi Unit (hari)", kind: "number" },
  { key: "default_warranty_service_days", label: "Garansi Servis (hari)", kind: "number" },
  { key: "replacement_grace_days", label: "Masa Minimum Garansi Pengganti (hari)", kind: "number" },
  { key: "stock_aging_alert_days", label: "Alert Stok Menua (hari)", kind: "number" },
  { key: "store_whatsapp_number", label: "Nomor WhatsApp Toko", kind: "text" },
  { key: "store_google_maps_url", label: "URL Google Maps Toko", kind: "url" },
  { key: "store_instagram_url", label: "URL Instagram Toko", kind: "url" },
  { key: "store_tiktok_url", label: "URL TikTok Toko", kind: "url" },
] as const;

export const allowedKeys: readonly string[] = APP_SETTINGS.map((s) => s.key);

export const numericKeys: readonly string[] = APP_SETTINGS.filter((s) => s.kind === "number").map((s) => s.key);

/** Public links shown on the catalog; must be HTTPS (empty = hidden). */
export const urlKeys: readonly string[] = APP_SETTINGS.filter((s) => s.kind === "url").map((s) => s.key);

export const urlPlaceholders: Readonly<Record<string, string>> = {
  store_google_maps_url: "https://maps.app.goo.gl/...",
  store_instagram_url: "https://www.instagram.com/...",
  store_tiktok_url: "https://www.tiktok.com/@...",
};

export const settingLabels = Object.fromEntries(
  APP_SETTINGS.map((s) => [s.key, s.label]),
);
