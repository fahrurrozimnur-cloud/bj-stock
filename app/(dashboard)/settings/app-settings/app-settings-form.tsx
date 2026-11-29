"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { AppSetting } from "./page";
import { settingLabels, numericKeys, storeScopedKeys, urlKeys, urlPlaceholders } from "@/lib/app-settings";
import { BRAND } from "@/lib/brand";
import { normalizeWhatsapp } from "@/lib/validation/whatsapp";

const fieldClass = "w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-base text-[var(--text-primary)] outline-none focus:border-[var(--brand-primary)] focus:ring-2 focus:ring-[var(--brand-primary)]/20";
const readOnlyClass = "w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-3 text-sm text-[var(--text-secondary)]";

export function AppSettingsForm({ settings, isOwner }: { settings: AppSetting[]; isOwner: boolean }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const groups = [
    {
      title: "Pengaturan bersama",
      note: "Database dipakai bersama; nilai ini berlaku untuk semua toko (garansi, alert stok).",
      items: settings.filter((s) => !storeScopedKeys.includes(s.key)),
    },
    {
      title: `Kontak & link katalog ${BRAND.name}`,
      note: `Khusus website ${BRAND.name}. Kosong = tombol disembunyikan.`,
      items: settings.filter((s) => storeScopedKeys.includes(s.key)),
    },
  ];

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const payload: Record<string, string> = {};
    new FormData(form).forEach((v, k) => {
      if (typeof v === "string") payload[k] = v;
    });

    setPending(true);
    setError("");
    setMessage("");
    try {
      const res = await fetch("/api/settings/app-settings", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await res.json();
      if (!res.ok) { setError(result.error ?? "Gagal menyimpan."); return; }
      setMessage("Pengaturan berhasil disimpan.");
      router.refresh();
    } catch {
      setError("Tidak dapat terhubung ke server.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      {error && <p className="mt-4 rounded-xl bg-red-950/40 p-4 text-sm text-red-400" role="alert">{error}</p>}
      {message && <p className="mt-4 rounded-xl bg-emerald-900/40 p-4 text-sm text-emerald-300" role="status">{message}</p>}

      <section className="mt-6 rounded-3xl bg-[var(--ink)] p-4 text-white sm:p-6">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-[var(--brand-accent)]">
          {isOwner ? "Edit Pengaturan" : "Lihat Pengaturan"}
        </p>
        <h2 className="mt-2 text-xl font-black">Nilai Default</h2>
        <form className="mt-4 space-y-3" onSubmit={save}>
          {groups.map((group) => (
            <div key={group.title} role="group" aria-label={group.title} className="space-y-3 border-t border-white/10 pt-4 first:border-t-0 first:pt-0">
              <div>
                <p className="text-sm font-black text-white">{group.title}</p>
                <p className="mt-0.5 text-xs font-medium text-white/55">{group.note}</p>
              </div>
              {group.items.map((s) => (
                <label key={s.key} className="block text-sm font-bold text-white/80">
                  {settingLabels[s.key] ?? s.key}
                  {isOwner ? (
                    numericKeys.includes(s.key) ? (
                      <input className={fieldClass} name={s.key} type="number" min={1} defaultValue={s.value} required />
                    ) : urlKeys.includes(s.key) ? (
                      <input className={fieldClass} name={s.key} type="url" defaultValue={s.value} placeholder={urlPlaceholders[s.key] ?? "https://..."} />
                    ) : (
                      <input
                        className={fieldClass}
                        name={s.key}
                        type="tel"
                        defaultValue={s.value}
                        placeholder="62812xxxxxxx"
                        maxLength={40}
                        inputMode="tel"
                        onBlur={(event) => {
                          if (s.key === "store_whatsapp_number") {
                            const next = normalizeWhatsapp(event.currentTarget.value);
                            if (next) event.currentTarget.value = next;
                          }
                        }}
                      />
                    )
                  ) : (
                    <div className={readOnlyClass}>{s.value || "—"}{numericKeys.includes(s.key) && " hari"}</div>
                  )}
                </label>
              ))}
            </div>
          ))}
          {isOwner && (
            <button
              className="w-full rounded-xl bg-[var(--brand-primary)] px-5 py-3 font-black text-white hover:bg-[var(--brand-strong)] disabled:cursor-wait disabled:opacity-60"
              disabled={pending}
              type="submit"
            >
              {pending ? "Menyimpan..." : "Simpan Pengaturan"}
            </button>
          )}
        </form>
        {!isOwner && (
          <p className="mt-3 text-xs text-white/50">Hanya Owner yang dapat mengubah nilai pengaturan ini.</p>
        )}
      </section>
    </>
  );
}
