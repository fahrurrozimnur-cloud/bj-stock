# Arsip migration BJ Stock (belum dipakai Optimus)

Folder ini berisi migration modul penjualan, garansi, servis, reservasi DP,
CRM, keuangan, laporan, dan upgrade/downgrade dari repo BJ Stock asal.

**Belum dijalankan ke database Optimus.** Empat file di sini terpotong di repo
asal, sehingga tidak bisa dijalankan apa adanya:

| File | Isi yang tersisa |
| --- | --- |
| `202607100009_sales_warranty.sql` | baris 1–52 dari 287 |
| `202607110001_service_module.sql` | baris 1–40 dari 590 |
| `202607110004_dynamic_sales_warranty.sql` | baris 1–16 dari 136 |
| `202607110005_finance_module.sql` | baris 325–427 dari 1179 |

File lain di folder ini bergantung pada keempat file di atas.

Fase katalog Optimus memakai `supabase/migrations/` (fondasi stok unit + katalog,
lihat `202611280001_optimus_catalog_foundation.sql`). Saat modul berikutnya
dibangun, ambil versi utuh dari pemilik BJ Stock atau tulis ulang modulnya, lalu
tambahkan sebagai migration baru di `supabase/migrations/` beserta test-nya.
Test lama BJ Stock ada di `supabase/tests-bj-archive/`.
