import Link from "next/link";
import Image from "next/image";
import { createClient } from "@/lib/supabase/server";
import { CatalogFilterBar } from "./filter-bar";
import { CatalogSortSheet } from "./sort-sheet";
import { CatalogViewTracker } from "./event-tracker";
import { CatalogHeader, type CatalogContactLinks } from "./catalog-header";
import { CatalogHeroSlider } from "./hero-slider";
import { formatCurrency } from "@/lib/format";
import { storeSettingKey } from "@/lib/brand";

export const dynamic = "force-dynamic";
export const revalidate = 60;

type CatalogUnit = {
  id_unit: string;
  brand: string;
  model: string | null;
  judul: string | null;
  spek_saat_ini: string | null;
  harga_listing: number;
  foto_url: string[] | null;
  updated_at: string;
  jenis_unit?: "Stok" | "Reseller" | null;
};

export default async function KatalogPage({
  searchParams,
}: {
  searchParams: Promise<{ price?: string; sort?: string }>;
}) {
  const sp = await searchParams;
  const supabase = await createClient();
  const [unitsRes, waRes, instagramRes, tiktokRes, mapsRes] = await Promise.all([
    supabase.rpc("get_catalog_units"),
    // Contacts are per store (shared database): Optimus reads store_*, Vision reads vision_store_*.
    supabase.rpc("get_store_setting", { p_key: storeSettingKey("store_whatsapp_number") }),
    supabase.rpc("get_store_setting", { p_key: storeSettingKey("store_instagram_url") }),
    supabase.rpc("get_store_setting", { p_key: storeSettingKey("store_tiktok_url") }),
    supabase.rpc("get_store_setting", { p_key: storeSettingKey("store_google_maps_url") }),
  ]);
  const units = (unitsRes.data ?? []) as CatalogUnit[];
  const contactLinks: CatalogContactLinks = {
    whatsappNumber: (waRes.data as string | null) ?? "",
    instagramUrl: (instagramRes.data as string | null) ?? "",
    tiktokUrl: (tiktokRes.data as string | null) ?? "",
    mapsUrl: (mapsRes.data as string | null) ?? "",
  };

  // Apply filters
  let filtered = [...units];
  if (sp.price === "under_2") filtered = filtered.filter((u) => u.harga_listing < 2_000_000);
  if (sp.price === "2_to_5") filtered = filtered.filter((u) => u.harga_listing >= 2_000_000 && u.harga_listing <= 5_000_000);
  if (sp.price === "over_5") filtered = filtered.filter((u) => u.harga_listing > 5_000_000);
  const byId = (a: CatalogUnit, b: CatalogUnit) => a.id_unit.localeCompare(b.id_unit);
  switch (sp.sort) {
    case "price_asc": filtered.sort((a, b) => a.harga_listing - b.harga_listing || byId(a, b)); break;
    case "price_desc": filtered.sort((a, b) => b.harga_listing - a.harga_listing || byId(a, b)); break;
    case "oldest": filtered.sort((a, b) => Date.parse(a.updated_at) - Date.parse(b.updated_at) || byId(a, b)); break;
    default: filtered.sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at) || byId(a, b));
  }

  const activePrice = sp.price ?? "";
  const activeSort = sp.sort ?? "newest";

  return (
    <main className="min-h-screen bg-[var(--background)] text-[var(--text-primary)]">
      <CatalogViewTracker />
      <CatalogHeader links={contactLinks} />

      <div className="mx-auto w-full max-w-6xl">
        <CatalogHeroSlider />
        <CatalogFilterBar activePrice={activePrice} activeSort={activeSort} />
        <CatalogSortSheet
          activeSort={activeSort}
          price={activePrice}
        />

        <div className="grid grid-cols-2 gap-3 px-5 pb-24 pt-4 sm:grid-cols-3 md:gap-4 md:px-6 md:pb-12 lg:grid-cols-4 xl:grid-cols-5">
          {filtered.map((unit) => {
            const photoUrl = unit.foto_url?.[0] ?? null;
            return (
              <Link
                key={unit.id_unit}
                href={`/katalog/${unit.id_unit}`}
                className="group flex flex-col overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--surface)] transition-shadow hover:shadow-md"
              >
                <div className="relative aspect-[4/3] bg-[var(--surface-2)]">
                  {photoUrl ? (
                    <Image src={photoUrl} alt="" fill className="object-cover" sizes="(max-width: 639px) calc((100vw - 52px) / 2), (max-width: 767px) calc((100vw - 64px) / 3), (max-width: 1023px) calc((100vw - 80px) / 3), (max-width: 1279px) calc((100vw - 96px) / 4), 208px" />
                  ) : (
<div className="flex h-full flex-col items-center justify-center gap-2 text-[var(--text-secondary)]/70">
                       <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="w-[38%]"><rect x="3" y="4" width="18" height="12" rx="1.5" /><path d="M2 18h20l-1.5 2h-17z" /></svg>
                       <span className="text-center text-[11px] font-medium">Foto belum tersedia</span>
                     </div>
                  )}
                </div>
                <div className="flex flex-1 flex-col p-3">
                  <p className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-[var(--text-secondary)]">{unit.brand.replace(/^OC\d+\s+/i, "")}</p>
                  <p className="text-[13.5px] font-bold leading-tight">{(unit.judul ?? unit.model ?? "—").replace(/^OC\d+\s+/i, "")}</p>
                  {unit.spek_saat_ini && (
                    <p className="mt-1 truncate font-mono text-[10.5px] text-[var(--text-secondary)]">{unit.spek_saat_ini}</p>
                  )}
                  <div className="mt-auto border-t border-dashed border-[var(--border)] pt-2">
                    <span className="font-mono text-[15px] font-bold text-[var(--brand-text)]">{formatCurrency(unit.harga_listing)}</span>
                    {unit.jenis_unit !== "Reseller" && (
                      <span className="block font-mono text-[9px] text-[var(--text-secondary)]/70">{unit.id_unit}</span>
                    )}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
        {filtered.length === 0 && (
          <p className="px-5 pb-24 text-center text-sm text-[var(--text-secondary)]">Tidak ada unit yang ditemukan.</p>
        )}
      </div>
    </main>
  );
}
