"""Konfigurasi worker: dibaca dari file .env di folder worker/ dan environment.

Tidak ada lokasi file yang di-hardcode: semua data (profil browser WhatsApp,
snapshot katalog, state, log) disimpan di DATA_DIR.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

WORKER_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = WORKER_DIR / ".env"


def _load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _default_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "OptimusWorker"
    return Path.home() / ".optimus-worker"


@dataclass(frozen=True)
class Config:
    supabase_url: str
    supabase_key: str
    catalog_number: str
    source_code: str
    cdp_port: int
    sync_interval_minutes: int
    browser_recycle_hours: float
    browser_path: str
    data_dir: Path

    @property
    def catalog_url(self) -> str:
        return f"https://web.whatsapp.com/catalog/{self.catalog_number}"

    @property
    def catalog_wid(self) -> str:
        return f"{self.catalog_number}@c.us"

    @property
    def cdp_base(self) -> str:
        return f"http://127.0.0.1:{self.cdp_port}"

    @property
    def profile_dir(self) -> Path:
        return self.data_dir / "browser-profile"

    @property
    def snapshot_file(self) -> Path:
        return self.data_dir / "optimus-catalog-live.json"

    @property
    def state_file(self) -> Path:
        return self.data_dir / "optimus_sync_state.json"

    @property
    def history_file(self) -> Path:
        return self.data_dir / "optimus_history.jsonl"

    @property
    def lock_file(self) -> Path:
        return self.data_dir / "optimus_sync.lock"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    def require_supabase(self) -> None:
        missing = [name for name, value in (
            ("SUPABASE_URL", self.supabase_url),
            ("SUPABASE_SECRET_KEY", self.supabase_key),
        ) if not value]
        if missing:
            raise RuntimeError(
                "Belum diisi di worker/.env: " + ", ".join(missing)
                + ". Salin .env.example menjadi .env lalu isi nilainya."
            )


def load_config() -> Config:
    file_values = _load_env_file(ENV_FILE)

    def get(name: str, default: str = "") -> str:
        value = os.environ.get(name)
        if value is None or value == "":
            value = file_values.get(name, default)
        return value.strip()

    number = "".join(ch for ch in get("WA_CATALOG_NUMBER", "6289618165758") if ch.isdigit())
    if not number:
        raise RuntimeError("WA_CATALOG_NUMBER harus berisi nomor WhatsApp Business, contoh 6289618165758")

    data_dir = Path(get("DATA_DIR") or _default_data_dir()).expanduser()
    return Config(
        supabase_url=get("SUPABASE_URL").rstrip("/"),
        # SUPABASE_SERVICE_ROLE_KEY diterima juga agar .env lama tetap jalan.
        supabase_key=get("SUPABASE_SECRET_KEY") or get("SUPABASE_SERVICE_ROLE_KEY"),
        catalog_number=number,
        source_code=get("SOURCE_CODE", "optimus-admin"),
        cdp_port=int(get("CDP_PORT", "9333")),
        sync_interval_minutes=max(5, int(get("SYNC_INTERVAL_MINUTES", "15"))),
        browser_recycle_hours=float(get("BROWSER_RECYCLE_HOURS", "12")),
        browser_path=get("BROWSER_PATH"),
        data_dir=data_dir,
    )
