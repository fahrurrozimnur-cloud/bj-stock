import Link from "next/link";
import { BRAND } from "@/lib/brand";
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { UnitForm } from "./unit-form";

export default async function NewUnitPage() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();

  if (data.user?.app_metadata.role !== "admin" && data.user?.app_metadata.role !== "owner") redirect("/units");

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-12">
      <Link className="text-sm font-bold text-[var(--brand-text)] hover:text-[var(--brand-text)]" href="/units">
        Kembali ke daftar
      </Link>
      <div className="mt-5 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm sm:p-8">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-[var(--brand-text)]">Input unit</p>
        <h1 className="mt-2 text-3xl font-black tracking-tight">Tambah unit baru</h1>
        <p className="mb-8 mt-2 text-[var(--text-secondary)]">Pilih Stok untuk unit milik {BRAND.name}, atau Reseller untuk katalog mitra tanpa modal dan Finance. ID otomatis setelah data tersimpan.</p>
        <UnitForm defaultDate={new Date().toISOString().slice(0, 10)} />
      </div>
    </main>
  );
}
