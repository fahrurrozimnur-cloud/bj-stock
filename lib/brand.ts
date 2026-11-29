import type { StaticImageData } from "next/image";
import optimusLogo from "@/assets/logo.png";
import visionLogo from "@/assets/brand/vision-logo.png";

/**
 * Satu kode untuk beberapa toko yang berbagi database yang sama.
 * Toko aktif dipilih saat build lewat env `NEXT_PUBLIC_STORE_BRAND`
 * ("optimus" default, "vision" untuk Vision Notebook).
 */
export type BrandId = "optimus" | "vision";

export type HeroSlide = {
  /** Path di bawah /public tanpa ekstensi; harus ada `<file>.webp` dan `<file>-blur.webp`. */
  readonly file: string;
  readonly caption: string;
  /** object-position untuk tampilan crop (mobile); diabaikan bila fit "contain". */
  readonly focus?: string;
  /** "contain" menampilkan gambar utuh (mis. poster bertulisan). */
  readonly fit?: "cover" | "contain";
};

export type Brand = {
  readonly id: BrandId;
  /** Nama toko lengkap, mis. untuk invoice, metadata, pesan WA. */
  readonly name: string;
  readonly city: string;
  /** Nama sistem internal (judul tab dashboard, login). */
  readonly systemName: string;
  /** Kata pertama wordmark nav dashboard: "<WORD> STOCK". */
  readonly navWordmark: string;
  readonly catalogTitle: string;
  readonly catalogDescription: string;
  readonly catalogTagline: string;
  /** Logo untuk next/image (login, nav, invoice, tanda terima). */
  readonly logo: StaticImageData;
  /** Logo di header katalog publik (file di /public). */
  readonly publicLogo: string;
  readonly icon: string;
  readonly appleIcon: string;
  /** Kelas latar header katalog publik. */
  readonly catalogHeaderClassName: string;
  readonly slides: readonly HeroSlide[];
  /**
   * Prefix kunci `app_settings` untuk pengaturan per toko (kontak & link katalog).
   * Pengaturan bisnis (garansi, dsb.) tetap bersama karena database dipakai bersama.
   */
  readonly settingsPrefix: string;
  readonly saleTestLocation: string;
};

const OPTIMUS: Brand = {
  id: "optimus",
  name: "Optimus Computindo",
  city: "Yogyakarta",
  systemName: "Optimus Stock",
  navWordmark: "OPTIMUS",
  catalogTitle: "Optimus Computindo — Katalog Laptop Bekas Yogyakarta",
  catalogDescription: "Katalog laptop bekas Optimus Computindo, Yogyakarta. Stok lengkap dan selalu update.",
  catalogTagline: "Katalog lengkap dan update.",
  logo: optimusLogo,
  publicLogo: "/logo.png",
  icon: "/brand/optimus/icon.png",
  appleIcon: "/brand/optimus/apple-icon.png",
  catalogHeaderClassName: "bg-[#9f1a21] bg-[url('/katalog-header.webp')] bg-cover bg-left-top md:bg-top",
  slides: [
    { file: "/slider/slide-01", caption: "Stok laptop second lengkap & siap pakai", focus: "50% 45%" },
    { file: "/slider/slide-02", caption: "Kunjungi toko kami di Rembug Building", focus: "50% 40%" },
    { file: "/slider/slide-03", caption: "Jl. Veteran No. 148, Yogyakarta", focus: "50% 52%" },
    { file: "/slider/slide-04", caption: "Cek & coba langsung unitnya di toko", focus: "50% 45%" },
    { file: "/slider/slide-05", caption: "Pilihan harga mulai 1 jutaan", focus: "50% 40%" },
    { file: "/slider/slide-06", caption: "Pelanggan puas bawa pulang ThinkPad", focus: "50% 45%" },
    { file: "/slider/slide-07", caption: "Transaksi cepat, pelanggan senang", focus: "50% 35%" },
    { file: "/slider/slide-08", caption: "Belum diupload, langsung laku", fit: "contain" },
    { file: "/slider/slide-09", caption: "Pelayanan ramah, pelanggan tersenyum", focus: "50% 45%" },
    { file: "/slider/slide-10", caption: "Laptop baru, semangat baru", focus: "50% 45%" },
  ],
  settingsPrefix: "",
  saleTestLocation: "Toko Optimus Computindo, Yogyakarta",
};

const VISION: Brand = {
  id: "vision",
  name: "Vision Notebook",
  city: "Yogyakarta",
  systemName: "Vision Stock",
  navWordmark: "VISION",
  catalogTitle: "Vision Notebook — Katalog Laptop Bekas Yogyakarta",
  catalogDescription: "Katalog laptop bekas Vision Notebook, Yogyakarta. Stok lengkap dan selalu update.",
  catalogTagline: "Katalog lengkap dan update.",
  logo: visionLogo,
  publicLogo: "/brand/vision/logo.png",
  icon: "/brand/vision/icon.png",
  appleIcon: "/brand/vision/apple-icon.png",
  // Gradasi teal logo + garis merah logo di bawah header.
  catalogHeaderClassName: "border-b-4 border-[#f81818] bg-[#005f74] bg-[linear-gradient(120deg,#00414f_0%,#007d99_55%,#00a0bf_100%)]",
  slides: [
    { file: "/brand/vision/slider/slide-01", caption: "Jual, beli & servis laptop", fit: "contain" },
    { file: "/brand/vision/slider/slide-02", caption: "Kunjungi toko kami di Jogja", focus: "50% 55%" },
    { file: "/brand/vision/slider/slide-03", caption: "Pelanggan puas bawa pulang laptop HP", focus: "50% 45%" },
    { file: "/brand/vision/slider/slide-04", caption: "Pilih laptop bareng teman, pulang senang", focus: "50% 50%" },
    { file: "/brand/vision/slider/slide-05", caption: "Cek & coba langsung unitnya di toko", focus: "50% 40%" },
    { file: "/brand/vision/slider/slide-06", caption: "Laptop pas, keluarga pun senang", focus: "50% 50%" },
    { file: "/brand/vision/slider/slide-07", caption: "ThinkPad andalan untuk kuliah & kerja", focus: "50% 40%" },
    { file: "/brand/vision/slider/slide-08", caption: "Transaksi cepat, garansi jelas", focus: "50% 40%" },
    { file: "/brand/vision/slider/slide-09", caption: "Pelayanan ramah, pelanggan tersenyum", focus: "50% 45%" },
    { file: "/brand/vision/slider/slide-10", caption: "Laptop baru, semangat baru", focus: "50% 40%" },
  ],
  settingsPrefix: "vision_",
  saleTestLocation: "Toko Vision Notebook, Yogyakarta",
};

const BRANDS: Readonly<Record<BrandId, Brand>> = { optimus: OPTIMUS, vision: VISION };

export function resolveBrandId(value: string | undefined): BrandId {
  return value?.trim().toLowerCase() === "vision" ? "vision" : "optimus";
}

export const BRAND: Brand = BRANDS[resolveBrandId(process.env.NEXT_PUBLIC_STORE_BRAND)];

/** Kunci `app_settings` milik toko aktif untuk pengaturan per toko. */
export function storeSettingKey(key: string): string {
  return `${BRAND.settingsPrefix}${key}`;
}
