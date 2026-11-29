import type { Metadata } from "next";
import { BRAND } from "@/lib/brand";

// Home page = public catalog (staff log in via /login; after login they land on /units).
export { default } from "./katalog/page";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: BRAND.catalogTitle,
  description: BRAND.catalogDescription,
};
