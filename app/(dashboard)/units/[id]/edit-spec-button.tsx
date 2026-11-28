"use client";

import { useState } from "react";
import { EditUnitForm } from "./edit-form";

type SpecData = {
  id_unit: string;
  brand: string;
  model: string | null;
  judul: string | null;
  spek_saat_ini: string | null;
  kondisi_fisik: string | null;
  kondisi_fungsi: string | null;
  modal_awal: number;
  total_modal: number;
  status: string;
};

export function EditSpecButton({ unit }: { unit: SpecData }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="rounded-xl border border-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-[var(--brand-text)] hover:bg-[var(--brand-primary)]/10"
      >
        Edit unit
      </button>
      <EditUnitForm unit={unit} open={open} onClose={() => setOpen(false)} />
    </>
  );
}
