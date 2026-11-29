"use client";

import Image from "next/image";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import type { AppRole } from "./items";
import { MobileDrawer } from "./mobile-drawer";
import { MobileNav } from "./mobile-nav";
import { BRAND } from "@/lib/brand";

export function MobileNavigation({ role, email, children }: { role: AppRole; email: string; children: ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="dashboard-frame flex min-w-0 flex-1 flex-col print:block print:overflow-visible md:min-h-0">
      <header className="sticky top-0 z-40 flex h-16 shrink-0 items-center justify-between border-b border-[var(--brand-strong)] bg-[var(--brand-primary)] px-4 text-white print:hidden md:hidden">
        <Link className="flex items-center gap-2 font-black tracking-tight" href="/units"><Image className="size-9" src={BRAND.logo} alt="" priority />{BRAND.navWordmark} <span className="text-[var(--on-brand-accent)]">STOCK</span></Link>
        <button className="flex size-11 flex-col items-center justify-center gap-1 rounded-xl border border-white/30" type="button" aria-label="Buka menu" onClick={() => setDrawerOpen(true)}>
          <span className="h-0.5 w-5 bg-[var(--surface)]" />
          <span className="h-0.5 w-5 bg-[var(--surface)]" />
          <span className="h-0.5 w-5 bg-[var(--surface)]" />
        </button>
      </header>
      <div className="dashboard-content flex min-w-0 flex-1 flex-col print:block print:overflow-visible md:min-h-0 md:overflow-x-hidden md:overflow-y-auto">
        {children}
      </div>
      <MobileNav role={role} onMore={() => setDrawerOpen(true)} />
      <MobileDrawer role={role} email={email} open={drawerOpen} onClose={() => setDrawerOpen(false)} />
    </div>
  );
}
