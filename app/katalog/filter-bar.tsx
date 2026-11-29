"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const prices = [
  { label: "Semua harga", value: "" },
  { label: "< Rp2jt", value: "under_2" },
  { label: "Rp2–5jt", value: "2_to_5" },
  { label: "> Rp5jt", value: "over_5" },
];

export function CatalogFilterBar({ activePrice, activeSort }: { activePrice: string; activeSort: string }) {
  // Catalog is served at both "/" (home) and "/katalog"; keep filters on the current one.
  const pathname = usePathname();
  return (
    <div className="space-y-2 px-5 pt-4 md:flex md:items-center md:justify-between md:space-y-0 md:px-6 md:pt-5">
      <div className="flex flex-nowrap gap-1 md:flex-wrap md:gap-1.5">
        {prices.map((price) => {
          const params = new URLSearchParams();
          if (price.value) params.set("price", price.value);
          if (activeSort !== "newest") params.set("sort", activeSort);
          const query = params.toString();
          return (
          <Link
            key={price.value}
            href={`${pathname}${query ? `?${query}` : ""}`}
            className={`shrink-0 whitespace-nowrap rounded-full border px-2.5 py-1.5 text-[11.5px] font-medium transition md:px-3 md:text-[12.5px] ${
              activePrice === price.value
                ? "border-[var(--brand-primary)] bg-[var(--brand-primary)] text-white"
                : "border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)]"
            }`}
          >
            {price.label}
          </Link>
          );
        })}
      </div>
      <div className="flex justify-end">
        <button
          type="button"
          className="flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[12.5px] font-medium text-[var(--text-primary)]"
          onClick={() => (document.getElementById("sortSheet") as HTMLDialogElement)?.showModal()}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-3.5 w-3.5"><path d="M4 6h16M7 12h10M10 18h4" /></svg>
          Urutkan
        </button>
      </div>
    </div>
  );
}
