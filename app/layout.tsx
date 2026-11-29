import type { Metadata } from "next";
import { BRAND } from "@/lib/brand";
import "./globals.css";

export const metadata: Metadata = {
  title: BRAND.systemName,
  description: `Sistem operasional ${BRAND.name}`,
  icons: {
    icon: [{ url: BRAND.icon, type: "image/png", sizes: "512x512" }],
    apple: [{ url: BRAND.appleIcon, type: "image/png", sizes: "180x180" }],
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id" data-brand={BRAND.id}>
      <body>{children}</body>
    </html>
  );
}
