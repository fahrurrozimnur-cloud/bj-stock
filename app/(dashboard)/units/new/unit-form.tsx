"use client";

import { useState, type FormEvent } from "react";
import { BRAND } from "@/lib/brand";
import { useRouter } from "next/navigation";

export function UnitForm({ defaultDate }: { defaultDate: string }) {
  const router = useRouter();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [kind, setKind] = useState<"Stok" | "Reseller">("Stok");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);

    const fd = new FormData(event.currentTarget);
    const data: Record<string, unknown> = {};
    fd.forEach((value, key) => {
      data[key] = value;
    });

    try {
      const response = await fetch("/api/units", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      const result = (await response.json()) as { idUnit?: string; error?: string };

      if (!response.ok || !result.idUnit) {
        setError(result.error ?? "Unit gagal disimpan.");
        return;
      }
      router.push(`/units/${result.idUnit}`);
    } catch {
      setError("Tidak dapat terhubung ke server.");
    } finally {
      setPending(false);
    }
  }

  const fieldClass =
    "mt-2 w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-base outline-none focus:border-[var(--brand-primary)] focus:ring-2 focus:ring-[var(--brand-primary)]/20";

  return (
    <form className="grid gap-5 md:grid-cols-2" onSubmit={submit}>
      <fieldset className="grid gap-3 rounded-xl border border-[var(--border)] p-4 sm:grid-cols-2 md:col-span-2">
        <legend className="px-2 text-sm font-black text-[var(--text-secondary)]">Jenis unit</legend>
        {(["Stok", "Reseller"] as const).map((option) => (
          <label className="flex min-h-11 items-center gap-3 rounded-lg border border-[var(--border)] px-4 py-3" key={option}>
            <input checked={kind === option} name="kind" onChange={() => setKind(option)} type="radio" value={option} />
            <span className="text-sm">
              <strong className="block font-bold">{option}</strong>
              <small className="text-[var(--text-secondary)]">{option === "Stok" ? `Stok milik ${BRAND.name}: modal + Finance` : "Katalog mitra: tanpa modal/Finance"}</small>
            </span>
          </label>
        ))}
      </fieldset>
      {kind === "Reseller" && <input name="sourceCode" type="hidden" value="optimus-admin" />}
      {kind === "Reseller" && (
        <>
          <label className="text-sm font-bold text-[var(--text-secondary)]">
            Source product ID <span className="text-red-400">*</span>
            <input className={fieldClass} inputMode="numeric" name="sourceProductId" pattern="[0-9]+" required />
          </label>
          <label className="text-sm font-bold text-[var(--text-secondary)]">
            Kode retailer
            <input className={fieldClass} name="sourceRetailerId" maxLength={100} />
          </label>
          <label className="text-sm font-bold text-[var(--text-secondary)] md:col-span-2">
            Judul <span className="text-red-400">*</span>
            <input className={fieldClass} name="title" maxLength={200} required />
          </label>
        </>
      )}
      <label className="text-sm font-bold text-[var(--text-secondary)]">
        Brand <span className="text-red-400">*</span>
        <input className={fieldClass} name="brand" maxLength={50} required />
      </label>
      <label className="text-sm font-bold text-[var(--text-secondary)]">
        Model
        <input className={fieldClass} name="model" maxLength={100} />
      </label>
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)]">
          Serial number
          <input className={fieldClass} name="serialNumber" maxLength={100} />
        </label>
      )}
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)]">
          Kondisi fisik <span className="text-red-400">*</span>
          <select className={fieldClass} name="physicalCondition" defaultValue="B" required>
            <option value="A">Grade A</option>
            <option value="B">Grade B</option>
            <option value="C">Grade C</option>
          </select>
        </label>
      )}
      {kind === "Reseller" ? (
        <>
          <label className="text-sm font-bold text-[var(--text-secondary)]">
            Harga normal <span className="text-red-400">*</span>
            <input className={fieldClass} min="1" name="listPrice" required step="1" type="number" />
          </label>
          <label className="text-sm font-bold text-[var(--text-secondary)]">
            Harga promo
            <input className={fieldClass} min="1" name="salePrice" step="1" type="number" />
          </label>
        </>
      ) : null}
      <label className="text-sm font-bold text-[var(--text-secondary)] md:col-span-2">
        Spesifikasi awal
        <textarea className={fieldClass} name="initialSpecs" maxLength={2000} rows={3} />
      </label>
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)] md:col-span-2">
          Kondisi fungsi
          <textarea className={fieldClass} name="functionalCondition" maxLength={2000} rows={3} />
        </label>
      )}
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)]">
          Sumber beli
          <input className={fieldClass} name="purchaseSource" maxLength={200} />
        </label>
      )}
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)]">
          Tanggal masuk <span className="text-red-400">*</span>
          <input className={fieldClass} name="entryDate" type="date" defaultValue={defaultDate} required />
        </label>
      )}
      {kind === "Stok" && (
        <label className="text-sm font-bold text-[var(--text-secondary)]">
          Modal awal <span className="text-red-400">*</span>
          <input className={fieldClass} name="initialCapital" type="number" min="1" step="1" required />
        </label>
      )}
      <p className="text-xs text-[var(--text-secondary)] md:col-span-2">Foto bisa ditambahkan setelah unit disimpan, di halaman detail unit.</p>
      {error && (
        <p className="rounded-xl bg-red-950/40 px-4 py-3 text-sm text-red-400 md:col-span-2" role="alert">
          {error}
        </p>
      )}
      <div className="flex justify-end md:col-span-2">
        <button
          className="rounded-xl bg-[var(--brand-primary)] px-6 py-3 font-bold text-white shadow-[0_0_18px_var(--brand-glow)] hover:bg-[var(--brand-strong)] disabled:cursor-wait disabled:opacity-60"
          type="submit"
          disabled={pending}
        >
          {pending ? "Menyimpan..." : "Simpan unit"}
        </button>
      </div>
    </form>
  );
}