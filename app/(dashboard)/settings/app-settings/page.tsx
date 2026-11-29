import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { AppSettingsForm } from "./app-settings-form";
import { allowedKeys, toStorageKey } from "@/lib/app-settings";
import { BRAND } from "@/lib/brand";

export const dynamic = "force-dynamic";

export type AppSetting = {
  key: string;
  value: string;
};

export default async function AppSettingsPage() {
  const supabase = await createClient();
  const { data: authData } = await supabase.auth.getUser();
  if (!authData.user) redirect("/scan");
  const role = authData.user.app_metadata.role;
  if (role !== "admin" && role !== "owner") redirect("/scan");

  const { data, error } = await supabase
    .from("app_settings")
    .select("key, value")
    .order("key");

  // Only keys the PATCH route accepts are editable; internal keys (unit_id_prefix,
  // unit_photo_public_base) stay out of the form, and new keys show even before a row exists.
  // Store-scoped keys read the active store's prefixed row (e.g. vision_store_whatsapp_number).
  const stored = new Map((data ?? []).map((s) => [s.key, s.value]));
  const settings: AppSetting[] = allowedKeys.map((key) => ({ key, value: stored.get(toStorageKey(key, BRAND.settingsPrefix)) ?? "" }));
  const isOwner = role === "owner";

  if (error) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-6 sm:px-6">
        <h1 className="text-2xl font-black text-[var(--text-primary)]">Pengaturan Aplikasi</h1>
        <p className="mt-2 rounded-xl bg-red-950/40 p-4 text-sm text-red-400">Gagal memuat pengaturan: {error.message}</p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-6 sm:px-6">
      <h1 className="text-2xl font-black text-[var(--text-primary)]">Pengaturan Aplikasi</h1>
      <p className="mt-1 text-sm text-[var(--text-secondary)]">
        {isOwner ? "Ubah nilai default, kontak, dan lokasi toko untuk katalog." : "Lihat nilai pengaturan (read-only)."}
      </p>
      <AppSettingsForm settings={settings} isOwner={isOwner} />
    </main>
  );
}
