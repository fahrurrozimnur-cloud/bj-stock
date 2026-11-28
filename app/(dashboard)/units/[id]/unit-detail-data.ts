import { z } from "zod";
import { createClient } from "@/lib/supabase/server";
import { unitDetailSchema, specHistorySchema } from "@/lib/validation/unit";

export type UnitDetailOk = {
  unit: z.infer<typeof unitDetailSchema>;
  specHistory: z.infer<typeof specHistorySchema>;
  isAdmin: boolean; isTeknisi: boolean; isOwner: boolean;
  warnings: string[];
};

export type UnitDetailResult =
  | { status: "not-found" }
  | { status: "error"; message: string }
  | ({ status: "ok" } & UnitDetailOk);

export async function loadUnitDetailData(id: string): Promise<UnitDetailResult> {
  const supabase = await createClient();
  // Fase katalog: upgrade log, bank stock, dan reservasi belum diaktifkan.
  const [unitResult, authResult, specHistoryResult] = await Promise.all([
    supabase.from("units").select("*").eq("id_unit", id).maybeSingle(),
    supabase.auth.getUser(),
    supabase.from("unit_spec_history").select("id_history, id_unit, spek_saat_ini, kondisi_fisik, kondisi_fungsi, changed_by, changed_at, catatan").eq("id_unit", id).order("changed_at", { ascending: false }),
  ]);

  if (!unitResult.data && !unitResult.error) return { status: "not-found" };

  const unit = unitDetailSchema.safeParse(unitResult.data);
  const specHistory = specHistorySchema.safeParse(specHistoryResult.data);

  if (unitResult.error || specHistoryResult.error || !unit.success || !specHistory.success) {
    let message = "Detail unit gagal dimuat.";
    if (unitResult.error) message += ` (Unit: ${unitResult.error.message})`;
    return { status: "error", message };
  }

  const isAdmin = ["admin", "owner"].includes(authResult.data.user?.app_metadata.role ?? "");
  const isTeknisi = authResult.data.user?.app_metadata.role === "teknisi";
  const isOwner = authResult.data.user?.app_metadata.role === "owner";

  const warnings: string[] = [];

  return {
    status: "ok",
    unit: unit.data,
    specHistory: specHistory.data,
    isAdmin, isTeknisi, isOwner,
    warnings,
  };
}
