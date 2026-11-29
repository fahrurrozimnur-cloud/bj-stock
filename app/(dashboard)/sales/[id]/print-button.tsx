"use client";

export function PrintButton({ label = "Cetak invoice" }: { label?: string }) {
  return (
    <button className="flex-1 whitespace-nowrap rounded-xl bg-[var(--brand-primary)] px-5 py-3 font-bold text-white shadow-[0_0_18px_var(--brand-glow)] hover:bg-[var(--brand-strong)] print:hidden sm:flex-none" type="button" onClick={() => window.print()}>
      {label}
    </button>
  );
}
