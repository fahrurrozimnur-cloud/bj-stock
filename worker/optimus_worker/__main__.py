"""Optimus catalog worker.

Pemakaian (dari folder worker/):
  python -m optimus_worker check      cek konfigurasi, koneksi Supabase, dan browser
  python -m optimus_worker login      buka WhatsApp Web untuk scan QR (sekali saja)
  python -m optimus_worker run-once   jalankan satu sync sekarang
  python -m optimus_worker loop       sync terus setiap SYNC_INTERVAL_MINUTES menit
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from logging.handlers import RotatingFileHandler

from . import browser
from .config import ENV_FILE, load_config
from .sync import run_once, short_report

log = logging.getLogger("optimus_worker")


def _setup_logging(cfg) -> None:
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    file_handler = RotatingFileHandler(cfg.log_dir / "worker.log", maxBytes=2_000_000, backupCount=5,
                                       encoding="utf-8")
    file_handler.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(file_handler)
    if sys.stdout is not None:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(fmt)
        root.addHandler(console)


def cmd_check(cfg) -> int:
    ok = True
    print(f"File konfigurasi : {ENV_FILE} {'(ada)' if ENV_FILE.exists() else '(BELUM ADA)'}")
    print(f"Folder data      : {cfg.data_dir}")
    print(f"Katalog WA       : {', '.join(cfg.catalog_numbers)}")
    try:
        cfg.require_supabase()
        from .mirror import Supabase

        db = Supabase(cfg)
        rows = db.get("/rest/v1/units?select=id_unit&jenis_unit=eq.Reseller&limit=1")
        print(f"Supabase         : OK ({cfg.supabase_url}), unit katalog terbaca: {len(rows)} contoh")
    except Exception as error:  # noqa: BLE001
        ok = False
        hint = " (cek SUPABASE_SECRET_KEY)" if "401" in str(error) or "403" in str(error) else ""
        print(f"Supabase         : GAGAL {error}{hint}")
    try:
        from .mirror import PHOTO_MAX_EDGE, webp_supported

        if webp_supported():
            print(f"Kompres foto     : OK (WebP, maks {PHOTO_MAX_EDGE} px)")
        else:
            ok = False
            print("Kompres foto     : GAGAL (Pillow tanpa WebP; jalankan ulang 1-INSTALL.bat)")
    except Exception as error:  # noqa: BLE001
        ok = False
        print(f"Kompres foto     : GAGAL ({error}; jalankan ulang 1-INSTALL.bat)")
    try:
        print(f"Browser          : {browser.find_browser(cfg)}")
    except Exception as error:  # noqa: BLE001
        ok = False
        print(f"Browser          : GAGAL ({error})")
    if browser.cdp_ready(cfg):
        state = "login & katalog siap" if browser.bridge_ready(cfg) else (
            "login, katalog belum siap" if browser.logged_in(cfg) else "BELUM login (jalankan login)")
        print(f"WhatsApp Web     : {state}")
    else:
        print("WhatsApp Web     : browser worker belum terbuka (akan dibuka otomatis saat sync)")
    return 0 if ok else 1


def cmd_login(cfg, qr_file: bool = False) -> int:
    print("Membuka WhatsApp Web di jendela browser khusus worker...")
    print("Di HP: WhatsApp > Perangkat tertaut > Tautkan perangkat, lalu scan QR di layar laptop.")
    if not browser.cdp_ready(cfg):
        browser.launch_browser(cfg, cfg.catalog_url)
    qr_path = cfg.data_dir / "whatsapp-qr.png"
    if qr_file:
        print(f"Mode server tanpa layar: screenshot QR diperbarui tiap 5 detik di {qr_path}")
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        if qr_file:
            browser.save_screenshot(cfg, qr_path)
        if browser.logged_in(cfg):
            print("Login berhasil. Menunggu katalog siap dibaca...")
            try:
                browser.ensure_session(cfg, wait_seconds=180)
                print("Katalog WhatsApp siap. Jangan tutup jendela browser worker.")
                return 0
            except Exception as error:  # noqa: BLE001
                print(f"Login OK, tapi katalog belum bisa dibaca: {error}")
                return 1
        time.sleep(3)
    print("Waktu habis (10 menit) menunggu scan QR. Jalankan lagi bila perlu.")
    return 1


def cmd_run_once(cfg) -> int:
    summary, ok = run_once(cfg)
    log.info(short_report(summary))
    (cfg.data_dir / "last_run.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    return 0 if ok else 1


def cmd_loop(cfg) -> int:
    interval = cfg.sync_interval_minutes * 60
    log.info("Worker berjalan: sync setiap %s menit. Tekan Ctrl+C untuk berhenti.", cfg.sync_interval_minutes)
    while True:
        started = time.monotonic()
        try:
            age = browser.browser_age_hours(cfg)
            if age is not None and age >= cfg.browser_recycle_hours and browser.cdp_ready(cfg):
                log.info("Browser worker sudah %.1f jam; dibuka ulang agar memori tetap ringan", age)
                browser.close_browser(cfg)
            cmd_run_once(cfg)
        except Exception as error:  # noqa: BLE001 — loop tidak boleh mati
            log.exception("Sync gagal: %s", error)
        time.sleep(max(30, interval - (time.monotonic() - started)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="optimus_worker", description="Sync katalog WhatsApp Optimus ke Supabase")
    parser.add_argument("command", choices=["check", "login", "run-once", "loop"])
    parser.add_argument("--qr-file", action="store_true",
                        help="(login) simpan screenshot QR ke DATA_DIR/whatsapp-qr.png untuk server tanpa layar")
    args = parser.parse_args(argv)
    cfg = load_config()
    _setup_logging(cfg)
    try:
        if args.command == "login":
            return cmd_login(cfg, qr_file=args.qr_file)
        return {"check": cmd_check, "run-once": cmd_run_once, "loop": cmd_loop}[args.command](cfg)
    except KeyboardInterrupt:
        return 130
    except RuntimeError as error:
        log.error(str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
