# PROJEK KATALOG WEBSITE OTOMATIS

Website katalog toko laptop yang **terisi dan ter-update otomatis dari katalog WhatsApp
Business**, plus dashboard internal (stok, penjualan, servis, garansi, keuangan).

Versi pertama: **Optimus Computindo**. Snapshot v1 disimpan di branch
`projek-katalog-website-otomatis-v1` (repo `fahrurrozimnur-cloud/bj-stock`). Pengembangan Optimus
berlanjut di branch `optimus`.

---

## 1. Cara kerja

```
 Katalog WhatsApp Business ──▶ Worker (laptop/PC toko, tiap 15 menit)
                                   │  produk + foto
                                   ▼
 GitHub (branch toko) ──push──▶ Vercel ──▶ Website katalog + dashboard
                                   │            ▲
                                   └────────────┴── Supabase (database + foto)
```

| Komponen | Isi | Catatan |
|---|---|---|
| **Kode** | Repo ini, satu branch per toko (Optimus: `optimus`) | Next.js 16 + Supabase. Berbasis BJ Stock (`mobimku/bj-stock`). |
| **Database** | 1 project Supabase per toko | Semua file `supabase/migrations/*.sql` + pengaturan di tabel `app_settings` |
| **Hosting** | 1 project Vercel per toko | Production branch = branch toko |
| **Worker** | Folder `worker/` | Membaca katalog WA lewat WhatsApp Web, menulis langsung ke Supabase. Panduan: `worker/README.md` |

Worker tidak bergantung pada Vercel atau GitHub. Website dan worker hanya bertemu di Supabase.

## 2. Instance yang sudah jalan

| | Optimus Computindo | Vision Notebook |
|---|---|---|
| Website | https://optimus-computindo.vercel.app | https://vision-notebook.vercel.app |
| Branch | `optimus` | `optimus` (sama; brand dari env) |
| Vercel | team `optimus-9c25`, project `optimus-computindo`, `syd1` | team `optimus-9c25`, project `vision-notebook`, `syd1` |
| `NEXT_PUBLIC_STORE_BRAND` | (kosong = `optimus`) | `vision` |
| Supabase | `hpxvwtzittvrudflwjel` (ap-southeast-2) | **sama** (database bersama) |
| Katalog WA | `6289618165758`, `6285601055758` | sama (stok bersama); tombol WA ke `6285601055758` |
| Kontak katalog | `app_settings.store_*` | `app_settings.vision_store_*` |
| Prefix ID unit | `OPT` | sama |
| Tema | gelap hitam/merah tua | gelap teal `#007D99` + merah logo |
| Worker | laptop Windows Owner | tidak perlu (worker Optimus mengisi keduanya) |

## 3. Membuat katalog untuk toko baru — checklist

Perkiraan waktu 1–2 jam, sebagian besar menunggu build dan sync foto pertama.

### A. Siapkan data toko
- [ ] Nama toko, kota/alamat singkat, nomor WhatsApp Business yang punya katalog
- [ ] Logo PNG persegi (latar transparen, ≥ 512 px)
- [ ] Warna aksen (atau pakai tema yang ada)
- [ ] Prefix ID unit 2–5 huruf (mis. `TKB`)

### Toko yang berbagi database dengan toko lain (contoh: Vision Notebook)
Pakai ini bila stok & konten sama dengan toko yang sudah ada. Tidak perlu project Supabase,
migration ulang, atau worker baru.
1. Tambah entri toko di `lib/brand.ts` (nama, logo `assets/brand/` + `public/brand/<toko>/`,
   header katalog, slider, `settingsPrefix` mis. `tokobaru_`) dan palet
   `:root[data-brand="<toko>"]` + versi `@media print` di `app/globals.css`.
2. Tambahkan id toko ke check `catalog_events.store` dan validasi `p_store` lewat migration baru
   (lihat `202611290001_catalog_events_store.sql`).
3. Vercel: project baru dari repo yang sama, env Supabase **sama** dengan toko induk +
   `NEXT_PUBLIC_STORE_BRAND=<toko>`, ignore build step hanya untuk branch toko, Production Branch = branch toko.
4. Supabase Auth → Redirect URLs: tambah `https://<domain>/**` (site URL tetap toko induk).
5. Owner mengisi kontak toko di Pengaturan → Pengaturan Aplikasi website toko tersebut.

### B. Kode (GitHub)
1. Buat branch baru dari `optimus` dengan nama **huruf kecil** (mis. `tokobaru`). Vercel
   membedakan huruf besar/kecil pada nama branch.
2. Ganti nama/alamat toko di semua file yang memuatnya:
   ```bash
   grep -rlE "Optimus|OPTIMUS|Yogyakarta" app components lib --include=*.ts --include=*.tsx
   ```
   Saat ini ada 20 file: label "Optimus Computindo", "Optimus Stock", "OPTIMUS STOCK", "Yogyakarta",
   teks pesan WA, invoice, dan tanda terima. Tinjau setiap hasil, jangan asal *replace-all*: ada teks
   kontrak di `app/(dashboard)/sales/sale-test-contract.ts`.
3. Ganti logo: `assets/logo.png` (asli), `public/logo.png` (256 px), `app/icon.png` (512 px),
   `app/apple-icon.png` (180 px).
4. Warna: ubah variabel `--brand-*`, `--background`, `--surface*` di blok `:root` dan blok
   `@media print` di `app/globals.css`. Komponen tidak memakai warna hardcode untuk tema.
5. `npx tsc --noEmit` dan `npx next build` harus lulus, lalu push branch.

### C. Database (Supabase)
1. Buat project Supabase baru (region terdekat; Optimus memakai Sydney).
2. Terapkan semua migration berurutan:
   ```bash
   SUPABASE_ACCESS_TOKEN=sbp_xxx python3 scripts/apply-migrations.py <project-ref>
   ```
   Token = **Personal Access Token** (Account → Access Tokens, diawali `sbp_`), bukan secret key project.
3. Isi `app_settings` (SQL Editor):
   ```sql
   insert into public.app_settings (key, value) values
     ('unit_id_prefix', 'TKB'),
     ('store_whatsapp_number', '62xxxxxxxxxx'),
     ('unit_photo_public_base', 'https://<project-ref>.supabase.co'),
     ('store_google_maps_url', '')
   on conflict (key) do update set value = excluded.value, updated_at = now();
   ```
   **Wajib** `unit_photo_public_base`. Tanpa itu semua foto ditolak dengan pesan "Public URL base is not configured".
4. Authentication → Settings: matikan *Allow new users to sign up*, isi **Site URL** dengan domain
   website dan tambahkan `https://<domain>/**` ke Redirect URLs.
5. Akun Owner: Authentication → Users → Add user (centang Auto Confirm), lalu:
   ```sql
   update auth.users
   set raw_app_meta_data = coalesce(raw_app_meta_data, '{}'::jsonb) || '{"role":"owner"}'::jsonb
   where email = 'email-owner@contoh.com';
   ```

### D. Hosting (Vercel)
1. Add New → Project → import repo (GitHub harus terhubung di Account → Authentication, dan
   aplikasi Vercel terpasang di repo).
2. **Settings → Environments → Production → Branch Tracking**: nama branch toko (huruf kecil).
3. Environment Variables (Production, Preview, Development):
   - `NEXT_PUBLIC_SUPABASE_URL` = `https://<project-ref>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY` = publishable key (`sb_publishable_…`)
   - `SUPABASE_SERVICE_ROLE_KEY` = secret key (`sb_secret_…`), **diisi pemilik toko sendiri**, jangan lewat chat
4. Settings → Functions: region dekat database (Sydney = `syd1`). Node.js 22.x.
5. Deployment Protection: Vercel Authentication hanya untuk **Preview**. Kalau diset untuk
   Production, katalog publik tidak bisa dibuka pelanggan.
6. Domains: tambahkan `<nama-toko>.vercel.app`. Kalau project di-rename, URL dashboard lama
   menampilkan "Project not found"; buka lewat nama baru.
7. Redeploy setelah semua env diisi.

### E. Worker
1. Salin folder `worker/` ke PC toko, isi `.env`:
   `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `WA_CATALOG_NUMBER` toko baru.
2. Windows: `1-INSTALL.bat` → `2-LOGIN-WHATSAPP.bat` (scan QR, **pakai nomor WA cadangan**)
   → `3-TES-SYNC.bat` → `4-AKTIFKAN-OTOMATIS.bat`. Linux: `worker/linux/install.sh`.
3. Biarkan `SOURCE_CODE=optimus-admin` (default). Fungsi database hanya menerima kode sumber
   ini. ID unit katalog berbentuk `RS-OPT-<id produk>` untuk semua toko. Ini hanya label internal
   dan tidak tampil di halaman katalog.

### F. Verifikasi
- [ ] `/katalog` tampil, jumlah produk sama dengan katalog WA yang *in stock*, foto muncul
- [ ] Tombol WhatsApp di detail produk membuka nomor toko yang benar
- [ ] Login Owner berhasil; Pengaturan → Akun menampilkan daftar akun (bukti secret key benar)
- [ ] Push kecil ke branch toko memicu deploy **Production** otomatis di Vercel
- [ ] Cek 360 px dan 390 px (aturan repo: mobile-first)

## 4. Jebakan yang sudah pernah terjadi

| Gejala | Penyebab & solusi |
|---|---|
| Migration "terpotong" / berisi `(Showing lines …)` | Sudah diperbaiki di upstream (`ae1d5f8`); `supabase/tests/historical-migration-integrity.mjs` menjaganya |
| Semua foto gagal, `commit_reseller_photo` HTTP 400 | `app_settings.unit_photo_public_base` belum diisi |
| Vercel: "Branch "Optimus" not found" | Nama branch harus huruf kecil persis |
| Vercel: "Project not found" di halaman Git | Membuka URL nama project lama setelah rename |
| `test:db` gagal di `get_cash_flow` / format jam | Jalankan `TZ=Asia/Jakarta npm run test:db`; test arus kas memakai tanggal tetap Juli–Agustus 2026 |
| "Email not confirmed" saat login pertama | Link konfirmasi berlaku 1 jam; email bawaan Supabase dibatasi 2/jam |
| Katalog kosong di build lokal dalam sandbox | Node `fetch` tidak memakai proxy sandbox; bukan bug aplikasi |

## 5. Keamanan
- Jangan pernah mengirim secret key, service role key, JWT secret, atau password lewat chat.
  Isi langsung di Vercel/Supabase/`.env`. Kalau terlanjur terkirim, buat ulang kuncinya.
- Pendaftaran publik Supabase dimatikan; akun staf dibuat Owner dari dashboard.
- Worker login dengan nomor WA cadangan: siapa pun yang memegang PC worker bisa membuka chat akun itu.
