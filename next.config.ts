import type { NextConfig } from "next";

const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "https://ksecrddwowrswfcbdknf.supabase.co";

const nextConfig: NextConfig = {
  images: {
    // Vercel Image Optimization dimatikan: kuota transformasi gambar paket Hobby habis
    // dan Vercel menjawab /_next/image dengan 402 OPTIMIZED_IMAGE_REQUEST_PAYMENT_REQUIRED,
    // sehingga foto unit di katalog tampil rusak (Desember 2026). Foto kini dimuat langsung
    // dari Supabase Storage (bucket publik). Komponen tetap memakai next/image + sizes,
    // jadi optimasi bisa diaktifkan lagi cukup dengan menghapus baris ini (mis. setelah
    // upgrade ke Vercel Pro). Lihat HANDOFF.md.
    unoptimized: true,
    remotePatterns: [new URL("/storage/v1/object/public/unit-photos/**", SUPABASE_URL)],
  },
};

export default nextConfig;
