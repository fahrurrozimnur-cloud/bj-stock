# Optimus Catalog Worker

Worker ini menyalin **katalog WhatsApp Business Optimus** ke website
(https://optimus-computindo.vercel.app/katalog) setiap 15 menit:

1. membuka WhatsApp Web di jendela browser khusus worker,
2. membaca katalog WA (nama, spek, harga, harga promo, status stok, foto),
3. menyimpan produk ke Supabase dan meng-upload fotonya,
4. produk yang stoknya habis atau disembunyikan di WA ikut hilang dari website.

Worker **hanya membaca katalog**. Chat, kontak, dan pesan tidak pernah dibuka.
Jika ada yang gagal (misalnya foto tidak bisa diunduh), produk itu disembunyikan dari
website. Data yang salah tidak akan pernah ditampilkan.

Diadaptasi dari [bj-stock-worker](https://github.com/0xrumha/bj-stock-worker) agar
jalan di Windows dan Linux tanpa path khusus server BJ.

## Yang dibutuhkan

- Laptop/PC Windows 10/11 (atau Linux) yang **menyala terus dan terhubung internet**
- Google Chrome (atau Microsoft Edge, yang sudah ada di Windows)
- **Secret key Supabase**: Supabase → Project Settings → API Keys → *Secret keys* (`sb_secret_…`)
- HP dengan WhatsApp untuk scan QR satu kali

## Cara pasang di Windows

Buka folder `worker` di File Explorer, lalu klik dua kali file-file ini **berurutan**:

| File | Fungsi |
|---|---|
| `1-INSTALL.bat` | Memasang Python (otomatis bila belum ada) dan kebutuhan worker. Notepad akan terbuka: isi `SUPABASE_SECRET_KEY=` dengan secret key Supabase, lalu **Save** dan tutup. |
| `2-LOGIN-WHATSAPP.bat` | Membuka WhatsApp Web di jendela browser khusus. Di HP: **WhatsApp → Perangkat tertaut → Tautkan perangkat**, lalu scan QR. Cukup sekali. |
| `3-TES-SYNC.bat` | Menjalankan satu kali sync. Sync pertama bisa beberapa menit karena meng-upload semua foto. Setelah selesai, cek katalog di website. |
| `4-AKTIFKAN-OTOMATIS.bat` | Worker jalan sendiri di latar belakang setiap 15 menit, dan otomatis hidup lagi setiap laptop dinyalakan dan login. |
| `5-MATIKAN-OTOMATIS.bat` | Mematikan worker otomatis. |
| `LIHAT-LOG.bat` | Membuka catatan aktivitas worker. |

Penting:
- **Jangan tutup jendela browser WhatsApp milik worker.** Kalau tidak sengaja tertutup,
  worker akan membukanya lagi pada sync berikutnya.
- Atur laptop agar **tidak sleep** saat dicolok listrik:
  Settings → System → Power → *When plugged in, put my device to sleep after* → **Never**.
- WA yang di-scan boleh nomor Optimus sendiri atau nomor lain. Worker membaca katalog
  nomor `WA_CATALOG_NUMBER` (default `6289618165758`).
- **Saran keamanan: pakai nomor WA cadangan** (bukan nomor utama toko). Siapa pun yang
  memegang komputer/server worker bisa membuka seluruh chat akun WA yang di-scan di sana.
  Katalog Optimus bersifat publik, jadi nomor cadangan sudah cukup untuk membacanya.
  Ini **wajib** bila worker dijalankan di server pihak lain (VPS/cloud).

### Pindah ke laptop toko

Salin seluruh folder `worker` ke laptop toko (tanpa folder `.venv`), lalu ulangi langkah 1–4.
Login WhatsApp perlu di-scan ulang di laptop baru. Matikan worker di laptop lama
(`5-MATIKAN-OTOMATIS.bat`) agar tidak ada dua worker yang jalan bersamaan.

## Cara pasang di Linux / server cloud

```bash
bash linux/install.sh              # laptop/PC Linux dengan desktop
bash linux/install.sh --headless   # server tanpa layar (pakai Xvfb)
```

Isi `.env`, lalu:

```bash
# laptop dengan desktop
.venv/bin/python -m optimus_worker login
# server tanpa layar: QR disimpan sebagai gambar ~/.optimus-worker/whatsapp-qr.png (diperbarui tiap 5 detik)
xvfb-run -a .venv/bin/python -m optimus_worker login --qr-file

.venv/bin/python -m optimus_worker run-once      # tes satu kali
systemctl --user enable --now optimus-worker     # jalan otomatis
loginctl enable-linger $USER                     # tetap jalan walau user logout
```

Di server tanpa layar, sesi login WhatsApp ikut tersimpan di profil browser worker. Selama
server tidak di-reset, QR cukup di-scan sekali.

## Perintah

```
python -m optimus_worker check      cek .env, koneksi Supabase, browser, status login WA
python -m optimus_worker login      login WhatsApp Web (scan QR)
python -m optimus_worker run-once   satu kali sync
python -m optimus_worker loop       sync terus setiap SYNC_INTERVAL_MINUTES
```

Data worker (profil browser, snapshot, log) disimpan di
`%LOCALAPPDATA%\OptimusWorker` (Windows) atau `~/.optimus-worker` (Linux).

## Masalah umum

| Pesan | Solusi |
|---|---|
| `Supabase: GAGAL HTTP 401` | `SUPABASE_SECRET_KEY` di `.env` salah. Salin ulang secret key dari Supabase. |
| `WhatsApp Web belum login` | Jalankan `2-LOGIN-WHATSAPP.bat` lalu scan QR. Ini juga bisa terjadi kalau perangkat tertaut dihapus di HP. |
| `Katalog WhatsApp belum bisa dibaca` | WhatsApp Web masih memuat. Tunggu 1–2 menit, lalu sync berikutnya biasanya berhasil. |
| `Chrome/Edge tidak ditemukan` | Pasang Google Chrome, atau isi `BROWSER_PATH` di `.env`. |
| `RPC commit_reseller_photo ditolak ...: Public URL base is not configured` | Di database belum ada pengaturan `unit_photo_public_base`. Isi tabel `app_settings` dengan key `unit_photo_public_base` dan value alamat project Supabase (contoh `https://xxxx.supabase.co`). Untuk Optimus sudah diisi. |

## Keamanan

- `.env` berisi secret key: **jangan** dikirim ke chat atau di-commit ke GitHub (sudah di-`.gitignore`).
- Browser worker memakai profil terpisah dan port kontrol (CDP) yang hanya bisa diakses dari laptop itu sendiri (127.0.0.1).
- Worker memakai fungsi internal WhatsApp Web, bukan API resmi. Kalau WhatsApp mengubah sistemnya, worker bisa berhenti berfungsi dan perlu diperbarui.

## Test

```bash
python -m unittest discover -s tests -v
```
