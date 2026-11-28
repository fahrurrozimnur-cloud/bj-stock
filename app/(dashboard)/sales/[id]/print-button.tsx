"use client";

export function PrintButton({ label = "Cetak invoice" }: { label?: string }) {
  return (
    <button className="flex-1 whitespace-nowrap rounded-xl bg-[var(--brand-primary)] px-5 py-3 font-bold text-white shadow-[0_0_18px_rgba(163,22,29,0.35)] hover:bg-[var(--brand-strong)] print:hidden sm:flex-none" type="button" onClick={() => window.print()}>
      {label}
    </button>
  );
}
