"""Satu siklus sync: pastikan sesi WA -> ambil katalog -> mirror ke Supabase -> state & riwayat.

Port dari optimus_sync_run.py (bj-stock-worker) tanpa ketergantungan Linux
(fcntl, skrip bash, path /home/bjserver). Kunci file lintas-platform mencegah
dua sync berjalan bersamaan.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from contextlib import contextmanager

from . import browser, catalog, mirror
from .config import Config

log = logging.getLogger("optimus_worker.sync")

HISTORY_RETENTION_RUNS = 2880  # ~30 hari pada interval 15 menit
PRUNE_BATCH = 100


@contextmanager
def exclusive_lock(path):
    """Kunci file non-blocking lintas-platform. Yield True bila didapat, False bila sibuk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+b")  # noqa: SIM115 — ditutup di finally
    acquired = False
    try:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                acquired = True
            except OSError:
                acquired = False
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except BlockingIOError:
                acquired = False
        yield acquired
    finally:
        if acquired:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        handle.close()


# ------------------------------------------------------------------ riwayat
_PRODUCT_ID_KEYS = ("source_product_id", "id", "product_id")
_PRODUCT_FIELD_ALIASES = {
    "price": ("harga_efektif", "price", "effective_price_idr", "list_price_idr", "sale_price_idr"),
    "availability": ("availability", "is_available"),
    "is_hidden": ("is_hidden",),
    "image_hashes": ("image_hashes",),
    "name": ("nama", "name"),
}


def _product_field_digest(products) -> dict:
    """Nilai field per produk (bukan hash) agar diff 24 jam bisa menjawab apa yang berubah."""
    digest: dict = {}
    for item in products or []:
        if not isinstance(item, dict):
            continue
        source_id = ""
        for key in _PRODUCT_ID_KEYS:
            value = item.get(key)
            if value is not None and value != "":
                source_id = str(value)
                break
        if not source_id:
            continue
        fields = {}
        for slot, aliases in _PRODUCT_FIELD_ALIASES.items():
            present = {key: item[key] for key in aliases if key in item}
            if present:
                fields[slot] = present if len(present) > 1 else next(iter(present.values()))
        digest[source_id] = fields
    return digest


def _media_fingerprint(image_hashes) -> str:
    hashes = [str(value) for value in image_hashes] if isinstance(image_hashes, list) else []
    return hashlib.sha256(json.dumps(hashes, separators=(",", ":")).encode()).hexdigest()


def _media_by_product(products) -> dict[str, str]:
    """Sidik jari foto per produk dari ``image_hashes`` WA (urutan foto ikut dihitung)."""
    return {
        str(item.get("source_product_id") or ""): _media_fingerprint(item.get("image_hashes") or [])
        for item in products or []
        if isinstance(item, dict) and str(item.get("source_product_id") or "")
    }


def _previous_media_by_product(prev_state: dict, prev_history_row: dict | None) -> dict[str, str] | None:
    """Sidik jari foto per produk dari run sebelumnya, atau None bila tidak diketahui.

    Sumber utama ``state.json`` (``media_by_product``). Worker versi lama belum menyimpannya,
    jadi sync pertama setelah update memakai ``field_digest`` di baris riwayat terakhir.
    """
    saved = prev_state.get("media_by_product") if isinstance(prev_state, dict) else None
    if isinstance(saved, dict):
        return {str(key): str(value) for key, value in saved.items()}
    digest = prev_history_row.get("field_digest") if isinstance(prev_history_row, dict) else None
    if isinstance(digest, dict):
        return {
            str(source_id): _media_fingerprint((fields or {}).get("image_hashes") or [])
            for source_id, fields in digest.items()
            if isinstance(fields, dict) or fields is None
        }
    return None


def media_changed_ids(current: dict[str, str], previous: dict[str, str] | None) -> set[str]:
    """Produk baru atau yang fotonya berubah sejak run sebelumnya.

    Tanpa data pembanding (``previous`` None), tidak ada yang dianggap berubah: foto yang
    sudah tampil dibiarkan, dan produk tanpa set foto sehat tetap diunggah oleh mirror_unit.
    """
    if previous is None:
        return set()
    return {source_id for source_id, fingerprint in current.items() if previous.get(source_id) != fingerprint}


def media_to_remember(current: dict[str, str], results) -> dict[str, str]:
    """Sidik jari yang disimpan ke state: produk yang gagal/ber-warning tidak dicatat
    supaya fotonya dicoba diunggah lagi di run berikutnya."""
    retry = set()
    for result in results or []:
        unit = str((result or {}).get("unit") or "")
        if unit.startswith("RS-OPT-") and (result.get("status") != "Listed" or "warning" in result):
            retry.add(unit[len("RS-OPT-"):])
    return {source_id: fingerprint for source_id, fingerprint in current.items() if source_id not in retry}


def _read_last_history_row(cfg: Config) -> dict | None:
    try:
        if not cfg.history_file.is_file():
            return None
        with cfg.history_file.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - 65536))
            chunk = handle.read()
        lines = [ln for ln in chunk.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        if not lines:
            return None
        row = json.loads(lines[-1])
        return row if isinstance(row, dict) else None
    except Exception:
        return None


def _classify_change(prev_digest, digest) -> tuple[str, list, list]:
    if not isinstance(prev_digest, dict) or not isinstance(digest, dict):
        return "none", [], []
    prev_ids, curr_ids = set(prev_digest), set(digest)
    removed_ids = sorted(prev_ids - curr_ids)
    added_ids = sorted(curr_ids - prev_ids)
    categories = set()
    if removed_ids:
        categories.add("removed")
    if added_ids:
        categories.add("added")
    for product_id in prev_ids & curr_ids:
        before = prev_digest.get(product_id) or {}
        after = digest.get(product_id) or {}
        if before.get("price") != after.get("price"):
            categories.add("price")
        if (before.get("is_hidden") != after.get("is_hidden")
                or before.get("availability") != after.get("availability")):
            categories.add("visibility")
        if before.get("image_hashes") != after.get("image_hashes"):
            categories.add("media")
    if not categories:
        return "none", removed_ids, added_ids
    if len(categories) == 1:
        return next(iter(categories)), removed_ids, added_ids
    return "mixed", removed_ids, added_ids


def _record_history(cfg: Config, record: dict) -> None:
    try:
        with cfg.history_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        with cfg.history_file.open("rb") as handle:
            count = sum(chunk.count(b"\n") for chunk in iter(lambda: handle.read(1 << 20), b""))
        if count > HISTORY_RETENTION_RUNS + PRUNE_BATCH:
            lines = cfg.history_file.read_text(encoding="utf-8").splitlines()
            tmp = cfg.history_file.with_suffix(".tmp")
            tmp.write_text("".join(line + "\n" for line in lines[-(HISTORY_RETENTION_RUNS + 1):]),
                           encoding="utf-8")
            os.replace(tmp, cfg.history_file)
    except Exception:
        return  # riwayat hanya observabilitas; jangan gagalkan sync


# --------------------------------------------------------------------- sync
def run_once(cfg: Config) -> tuple[dict, bool]:
    """Jalankan satu sync. Return (ringkasan JSON-able, ok)."""
    cfg.require_supabase()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(cfg.lock_file) as acquired:
        if not acquired:
            return {"status": "skipped", "reason": "sync_already_running"}, True
        try:
            browser.ensure_session(cfg)
        except Exception as error:
            return {"error": "session_unavailable", "detail": str(error)[:400]}, False
        try:
            fetch_summary = catalog.fetch_catalog(cfg)
        except Exception as error:
            return {"error": "fetch_failed", "detail": str(error)[:400]}, False
        if not fetch_summary.get("pagination_complete"):
            return {"error": "fetch_incomplete", "detail": "katalog tidak terbaca lengkap"}, False

        snapshot = json.loads(cfg.snapshot_file.read_text(encoding="utf-8"))
        sha = snapshot.get("snapshot_sha256") or ""
        media_identity = sorted(
            ({"source_product_id": str(item.get("source_product_id") or ""),
              "image_hashes": item.get("image_hashes") or []}
             for item in snapshot.get("products") or []),
            key=lambda item: item["source_product_id"],
        )
        media_sha = hashlib.sha256(
            json.dumps(media_identity, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        prev: dict = {}
        if cfg.state_file.exists():
            try:
                prev = json.loads(cfg.state_file.read_text(encoding="utf-8"))
            except ValueError:
                prev = {}
        changed = prev.get("snapshot_sha256") != sha
        media_changed = prev.get("media_sha256") != media_sha
        prev_row = _read_last_history_row(cfg)
        # Hanya produk baru / yang fotonya berubah yang diunggah; foto lain dibiarkan.
        media_by_product = _media_by_product(snapshot.get("products"))
        changed_media = media_changed_ids(media_by_product, _previous_media_by_product(prev, prev_row))

        try:
            summary, ok = mirror.run_mirror(cfg, snapshot, media_changed_ids=changed_media)
        except Exception as error:
            return {"error": "mirror_failed", "detail": f"{type(error).__name__}: {error}"[:400]}, False

        summary.update({"snapshot_sha256": sha, "changed_vs_previous": changed,
                        "media_changed_vs_previous": media_changed,
                        "media_changed_products": len(changed_media),
                        "product_count": snapshot.get("product_count")})
        state = {"snapshot_sha256": sha, "media_sha256": media_sha,
                 "generated_at": snapshot.get("generated_at"),
                 "changed": changed, "media_changed": media_changed,
                 "media_by_product": media_to_remember(media_by_product, summary.get("media"))}
        cfg.state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

        digest = _product_field_digest(snapshot.get("products"))
        change_class, removed_ids, added_ids = _classify_change(
            prev_row.get("field_digest") if prev_row else None, digest)
        _record_history(cfg, {
            "generated_at": state["generated_at"],
            "snapshot_sha256": sha,
            "media_sha256": media_sha,
            "product_count": snapshot.get("product_count"),
            "pagination_complete": snapshot.get("pagination_complete"),
            "changed": changed,
            "media_changed": media_changed,
            "field_digest": digest,
            "change_class": change_class,
            "removed_ids": removed_ids,
            "added_ids": added_ids,
            "prev_generated_at": prev_row.get("generated_at") if prev_row else None,
            "removed_reason": None,
        })
        return summary, ok


def short_report(summary: dict) -> str:
    """Ringkasan satu baris untuk log/konsol (tanpa URL atau kunci)."""
    if "error" in summary:
        return f"GAGAL [{summary['error']}]: {summary.get('detail', '')}"
    if summary.get("status") == "skipped":
        return "Dilewati: sync lain masih berjalan"
    errors = [m for m in summary.get("media", []) if m.get("status") != "Listed"]
    text = (f"OK: {summary.get('product_count')} produk di katalog WA, "
            f"{summary.get('listed', 0)} tampil di website, {summary.get('kept_hidden', 0)} disembunyikan"
            f"{' (ada perubahan)' if summary.get('changed_vs_previous') else ' (tidak ada perubahan)'}")
    if errors:
        text += "; gagal: " + ", ".join(f"{m['unit']} ({m.get('error', '')[:80]})" for m in errors[:5])
    return text
