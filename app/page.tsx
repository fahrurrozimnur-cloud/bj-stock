import type { Metadata } from "next";

// Home page = public catalog (staff log in via /login; after login they land on /units).
export { default } from "./katalog/page";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Optimus Computindo — Katalog Laptop Bekas Yogyakarta",
  description: "Katalog laptop bekas Optimus Computindo, Yogyakarta. Stok lengkap dan selalu update.",
};
