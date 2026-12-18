"""Mirror produk katalog ke Supabase: ingest unit + foto ke Storage + Listed/Delisted.

Port dari optimus_media_sync.py (bj-stock-worker). Logika bisnis dipertahankan
apa adanya; yang diubah hanya sumber kredensial (Config) dan lokasi snapshot.

Alur per run:
  snapshot JSON -> RPC ingest_reseller_catalog_snapshot -> per produk: unduh foto
  (validasi magic bytes, decode, bukan gambar hitam) -> kecilkan ke WebP (sisi
  terpanjang maks 1280 px) -> SHA-256 -> upload ke bucket ``unit-photos`` -> commit
  set foto -> unit Listed -> RPC finalize.

Foto dikecilkan karena website memuatnya langsung dari Supabase Storage (optimizer
gambar Vercel dimatikan, lihat next.config.ts). Hanya produk baru atau produk yang
fotonya berubah di WA yang diunggah (``media_changed_ids`` dari sync.py); foto lama
yang sudah tampil dibiarkan apa adanya (keputusan Owner 2026-12-18).

Fail-closed: gagal media pada sebuah produk membuat unit itu Delisted (tidak tampil
di katalog publik). Tidak pernah menulis ke Finance/Sales.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .config import Config

BUCKET = "unit-photos"
MAX_PHOTOS = 4
MIN_VALID_PHOTOS = 1  # Keputusan owner BJ 2026-09-02: >=1 foto valid cukup untuk Listed
ALLOWED_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MIN_BYTES = 4096
# Foto yang diunggah ke website: WebP, sisi terpanjang maks 1280 px, kualitas 75.
# Foto WA 1200x1600 (~300 KB JPEG) menjadi 960x1280 (~30-200 KB), sekitar 27% ukuran asli.
PHOTO_MAX_EDGE = 1280
PHOTO_WEBP_QUALITY = 75
PHOTO_CONTENT_TYPE = "image/webp"
OC_PREFIX = re.compile(r"^OC\d+\s+", re.IGNORECASE)


def clean_public_name(value: object) -> str:
    """Buang penanda OC internal Optimus dari teks yang tampil ke pelanggan."""
    return OC_PREFIX.sub("", str(value or "").strip()).strip()


def derive_brand(name: str) -> str:
    clean = clean_public_name(name)
    if not clean:
        raise ValueError("product name is empty")
    token = clean.split()[0]
    canonical = {
        "acer": "Acer", "asus": "Asus", "dell": "Dell", "hp": "HP",
        "lenovo": "Lenovo", "msi": "MSI", "toshiba": "Toshiba",
    }
    return canonical.get(token.casefold(), token)


def derive_identity(name: str) -> tuple[str, str]:
    clean = clean_public_name(name)
    brand = derive_brand(clean)
    tokens = clean.split(maxsplit=1)
    model = tokens[1].strip() if len(tokens) == 2 else ""
    if not model:
        raise ValueError("product model is empty")
    return brand, model


def normalize_snapshot(snapshot: dict) -> tuple[list[dict], list[dict]]:
    """Validasi snapshot lengkap; pisahkan payload DB dari payload media.

    Payload RPC sengaja tidak memuat URL gambar WhatsApp (privat & kedaluwarsa).
    """
    if snapshot.get("pagination_complete") is not True:
        raise ValueError("catalog snapshot is incomplete")
    products = snapshot.get("products")
    if not isinstance(products, list):
        raise ValueError("catalog products are not a list")
    if snapshot.get("product_count") not in (None, len(products)):
        raise ValueError("catalog product_count does not match products")

    seen: set[str] = set()
    rpc_items: list[dict] = []
    media_items: list[dict] = []
    for source in products:
        if not isinstance(source, dict):
            raise ValueError("catalog product is not an object")
        source_id = str(source.get("source_product_id") or "").strip()
        if not source_id.isdigit() or source_id in seen:
            raise ValueError(f"invalid or duplicate source_product_id: {source_id!r}")
        seen.add(source_id)

        name = clean_public_name(source.get("name"))
        list_price = source.get("list_price_idr")
        sale_price = source.get("sale_price_idr")
        if not name or not isinstance(list_price, (int, float)) or list_price <= 0:
            raise ValueError(f"invalid product name or price for {source_id}")
        if sale_price is not None and (not isinstance(sale_price, (int, float)) or sale_price <= 0):
            raise ValueError(f"invalid sale price for {source_id}")

        publicly_available = (
            source.get("availability") == "in stock"
            and not bool(source.get("is_hidden"))
            and not bool(source.get("is_sanctioned"))
        )
        brand, model = derive_identity(name)
        rpc_items.append({
            "source_product_id": source_id,
            "brand": brand,
            "model": model,
            "name": name,
            "description": source.get("description"),
            "currency": source.get("currency") or "IDR",
            "list_price": list_price,
            "sale_price": sale_price,
            "availability": "in stock" if publicly_available else "out of stock",
            "retailer_id": source.get("retailer_id"),
        })
        if publicly_available:
            media_items.append({**source, "source_product_id": source_id, "name": name})
    return rpc_items, media_items


class SupabaseError(RuntimeError):
    """HTTP error dari Supabase beserta pesan penolakan (tanpa kunci/URL bertanda tangan)."""


def _open(request: urllib.request.Request, timeout: float, what: str):
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            body = json.loads(error.read() or b"{}")
            detail = body.get("message") or body.get("error") or body.get("msg") or ""
        except Exception:  # noqa: BLE001
            pass
        raise SupabaseError(f"{what} ditolak Supabase (HTTP {error.code}){': ' + detail if detail else ''}") from error


class Supabase:
    """Klien REST minimal (urllib) dengan secret key Supabase."""

    def __init__(self, cfg: Config):
        cfg.require_supabase()
        self.base = cfg.supabase_url
        self.key = cfg.supabase_key

    def _headers(self, extra: dict | None = None) -> dict:
        headers = {"apikey": self.key, "Authorization": f"Bearer {self.key}"}
        headers.update(extra or {})
        return headers

    def get(self, path: str, timeout: float = 30):
        request = urllib.request.Request(self.base + path, headers=self._headers())
        with _open(request, timeout, "GET " + path.split("?")[0]) as response:
            return json.loads(response.read())

    def rpc(self, name: str, payload: dict) -> dict:
        request = urllib.request.Request(
            f"{self.base}/rest/v1/rpc/{name}",
            data=json.dumps(payload).encode(),
            method="POST",
            headers=self._headers({"Content-Type": "application/json", "Prefer": "return=representation"}),
        )
        with _open(request, 60, f"RPC {name}") as response:
            return json.loads(response.read())

    def patch(self, path: str, payload: dict) -> None:
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            method="PATCH",
            headers=self._headers({"Content-Type": "application/json", "Prefer": "return=minimal"}),
        )
        with _open(request, 30, "PATCH " + path.split("?")[0]) as response:
            response.read()

    def upload(self, path: str, body: bytes, content_type: str) -> str:
        url = f"{self.base}/storage/v1/object/{BUCKET}/{urllib.parse.quote(path, safe='/-_.~')}"
        request = urllib.request.Request(
            url, data=body, method="POST",
            headers=self._headers({"Content-Type": content_type, "x-upsert": "true"}),
        )
        with _open(request, 120, "Upload foto") as response:
            response.read()
        return f"{self.base}/storage/v1/object/public/{BUCKET}/{path}"


def fetch_known_source_ids(db: Supabase, source_code: str) -> set[str]:
    rows = db.get(
        "/rest/v1/units?select=source_product_id"
        f"&jenis_unit=eq.Reseller&source_code=eq.{urllib.parse.quote(source_code)}"
    )
    return {
        str(row.get("source_product_id") or "").strip()
        for row in rows
        if str(row.get("source_product_id") or "").strip().isdigit()
    }


def fetch_image(url: str) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers={"Range": "bytes=0-10485759", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body = response.read()
        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_TYPES:
        # WhatsApp menyajikan JPEG untuk foto katalog; magic bytes sebagai cadangan.
        if body[:3] == b"\xff\xd8\xff":
            content_type = "image/jpeg"
        elif body[:8] == b"\x89PNG\r\n\x1a\n":
            content_type = "image/png"
        elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            content_type = "image/webp"
        else:
            raise ValueError(f"unsupported content type {content_type!r}")
    if len(body) < MIN_BYTES:
        raise ValueError("image too small")
    if content_type == "image/jpeg" and body[:3] != b"\xff\xd8\xff":
        raise ValueError("JPEG magic mismatch")
    if content_type == "image/png" and body[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG magic mismatch")
    if content_type == "image/webp" and (body[:4] != b"RIFF" or body[8:12] != b"WEBP"):
        raise ValueError("WebP magic mismatch")
    return body, content_type


def decode_and_validate(body: bytes) -> None:
    from io import BytesIO

    from PIL import Image

    with Image.open(BytesIO(body)) as image:
        image.load()
        if image.width < 200 or image.height < 200:
            raise ValueError("image dimensions too small")
        histogram = image.convert("L").histogram()
        if sum(histogram[:16]) / sum(histogram) > 0.98:
            raise ValueError("image is effectively black")


def webp_supported() -> bool:
    from PIL import features

    return bool(features.check("webp"))


def optimize_photo(body: bytes) -> bytes:
    """Kecilkan foto untuk website: WebP, sisi terpanjang maks ``PHOTO_MAX_EDGE``.

    Orientasi EXIF diterapkan lalu metadata (EXIF/GPS) dibuang; profil warna ICC
    dipertahankan. Latar transparan diisi putih. Foto kecil tidak diperbesar.
    Hasilnya deterministik untuk input yang sama, sehingga path ``<pos>-<sha256>``
    tetap stabil antar sync.
    """
    from io import BytesIO

    from PIL import Image, ImageOps

    if not webp_supported():
        raise RuntimeError("Pillow tanpa dukungan WebP; jalankan ulang 1-INSTALL.bat")
    with Image.open(BytesIO(body)) as source:
        icc_profile = source.info.get("icc_profile")
        image = ImageOps.exif_transpose(source)
        if image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, (255, 255, 255))
            image.paste(rgba, mask=rgba.getchannel("A"))
        else:
            image = image.convert("RGB")
        image.thumbnail((PHOTO_MAX_EDGE, PHOTO_MAX_EDGE), Image.Resampling.LANCZOS)
        options = {"quality": PHOTO_WEBP_QUALITY, "method": 6}
        if icc_profile:
            options["icc_profile"] = icc_profile
        output = BytesIO()
        image.save(output, "WEBP", **options)
    return output.getvalue()


def ensure_photo_set(db: Supabase, unit_id: str) -> tuple[str, bool]:
    """Set tujuan upload (set terpilih bila ada). Return (id_set, sudah_terpilih)."""
    sets = db.get(
        "/rest/v1/unit_photo_sets?select=id_set,is_selected,deletion_pending"
        "&order=is_selected.desc,display_ordinal.asc"
        f"&id_unit=eq.{urllib.parse.quote(unit_id)}"
    )
    if not sets:
        created = db.rpc("create_unit_photo_set", {"p_id_unit": unit_id})
        return created["id_set"], bool(created.get("is_selected"))
    usable = next((row for row in sets if not row.get("deletion_pending")), sets[0])
    return usable["id_set"], bool(usable.get("is_selected"))


def _set_photo_count(db: Supabase, id_set: str) -> int:
    return len(db.get(f"/rest/v1/unit_photos?select=position&id_set=eq.{id_set}"))


def select_photo_set(db: Supabase, unit_id: str, id_set: str) -> None:
    """Jadikan ``id_set`` set terpilih (RPC swap atomik untuk set 4 foto)."""
    if _set_photo_count(db, id_set) == 4:
        db.rpc("select_unit_photo_set", {"p_id_unit": unit_id, "p_id_set": id_set})
        return
    selected = db.get(
        f"/rest/v1/unit_photo_sets?select=id_set&id_unit=eq.{urllib.parse.quote(unit_id)}&is_selected=eq.true"
    )
    if selected and str(selected[0].get("id_set")) != id_set:
        raise RuntimeError(f"refusing direct photo-set select: another set is selected for {unit_id}")
    db.patch(f"/rest/v1/unit_photo_sets?id_set=eq.{id_set}", {"is_selected": True, "updated_at": "now()"})


def set_visibility(db: Supabase, source_product_id: str, status: str) -> None:
    db.rpc("set_reseller_visibility", {"p_source_product_id": source_product_id, "p_status": status})


def fetch_existing_mirror_state(db: Supabase, unit_id: str) -> dict | None:
    try:
        sets = db.get(f"/rest/v1/unit_photo_sets?select=id_set,is_selected&id_unit=eq.{urllib.parse.quote(unit_id)}",
                      timeout=20)
    except SupabaseError:
        return None
    if not sets:
        return None
    selected_set = next((s for s in sets if s.get("is_selected")), sets[0])
    try:
        photos = db.get(f"/rest/v1/unit_photos?select=position&id_set=eq.{selected_set['id_set']}", timeout=20)
    except SupabaseError:
        photos = []
    return {"has_selected_set": bool(selected_set.get("is_selected")), "photo_count": len(photos)}


def _healthy(existing: dict | None) -> bool:
    return bool(existing and existing.get("has_selected_set")
                and existing.get("photo_count", 0) >= MIN_VALID_PHOTOS)


def mirror_unit(db: Supabase, item: dict, *, reuse_complete: bool = False) -> dict:
    source_id = str(item["source_product_id"])
    unit_id = f"RS-OPT-{source_id}"
    if reuse_complete:
        existing = fetch_existing_mirror_state(db, unit_id)
        if _healthy(existing):
            set_visibility(db, source_id, "Listed")
            return {"unit": unit_id, "photos": existing["photo_count"], "status": "Listed", "reused": True}
    mirrored = 0
    id_set, already_selected = ensure_photo_set(db, unit_id)
    # Jangan kosongkan set: commit_reseller_photo meng-upsert per posisi.
    for url in item.get("image_urls") or []:
        if mirrored >= MAX_PHOTOS:
            break
        original, _original_type = fetch_image(url)
        decode_and_validate(original)
        body = optimize_photo(original)
        content_type = PHOTO_CONTENT_TYPE
        digest = hashlib.sha256(body).hexdigest()
        path = f"{unit_id}/{id_set}/{mirrored + 1}-{digest}.{ALLOWED_TYPES[content_type]}"
        public_url = db.upload(path, body, content_type)
        commit = db.rpc("commit_reseller_photo", {
            "p_id_unit": unit_id,
            "p_id_set": id_set,
            "p_position": mirrored + 1,
            "p_storage_path": path,
            "p_public_url": public_url,
            "p_content_type": content_type,
            "p_byte_size": len(body),
            "p_checksum": digest,
        })
        if not commit:
            raise RuntimeError(f"commit_unit_photo rejected position {mirrored + 1} for {unit_id}")
        mirrored += 1
    if mirrored < MIN_VALID_PHOTOS:
        raise RuntimeError(f"only {mirrored} valid photos for {unit_id}")
    if mirrored == MAX_PHOTOS or not already_selected:
        # Set 1-3 foto juga dipilih: tanpa set terpilih foto tidak tampil di katalog
        # (MIN_VALID_PHOTOS = 1) dan unit diunggah ulang setiap sync.
        select_photo_set(db, unit_id, id_set)
    set_visibility(db, source_id, "Listed")
    return {"unit": unit_id, "photos": mirrored, "status": "Listed"}


def run_mirror(cfg: Config, snapshot: dict, *, reuse_complete: bool = False,
               media_changed_ids: set[str] | None = None) -> tuple[dict, bool]:
    """Ingest + mirror satu snapshot. Return (summary, ok).

    ``media_changed_ids``: ID produk yang fotonya berubah (atau produk baru). Bila diisi,
    hanya produk itu yang fotonya diunggah ulang; produk lain memakai set foto yang sudah
    ada selama masih sehat. Bila None, ``reuse_complete`` berlaku untuk semua produk.
    """
    ingest_payload, media_items = normalize_snapshot(snapshot)
    db = Supabase(cfg)
    known_source_ids = fetch_known_source_ids(db, cfg.source_code)
    run_id = uuid.uuid4()
    snapshot_sha = snapshot.get("snapshot_sha256") or hashlib.sha256(
        json.dumps(snapshot["products"], sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    ingest = db.rpc("ingest_reseller_catalog_snapshot", {
        "p_run_id": str(run_id),
        "p_source_code": cfg.source_code,
        "p_items": ingest_payload,
        "p_snapshot_sha256": snapshot_sha,
    })

    results = []
    for item in media_items:
        reuse = (reuse_complete if media_changed_ids is None
                 else str(item["source_product_id"]) not in media_changed_ids)
        try:
            results.append(mirror_unit(db, item, reuse_complete=reuse))
        except Exception as error:  # noqa: BLE001 — fail-closed per produk
            unit_id = f"RS-OPT-{item['source_product_id']}"
            existing = fetch_existing_mirror_state(db, unit_id)
            if _healthy(existing):
                # Unit sudah punya set foto lengkap dari run sebelumnya: tetap Listed.
                set_visibility(db, item["source_product_id"], "Listed")
                results.append({"unit": unit_id, "status": "Listed", "kept": True,
                                "warning": f"{type(error).__name__}: {error}"})
                continue
            results.append({"unit": unit_id, "status": "Delisted", "error": f"{type(error).__name__}: {error}"})
            set_visibility(db, item["source_product_id"], "Delisted")

    current_source_ids = {str(item["source_product_id"]) for item in ingest_payload}
    finalize = db.rpc("finalize_reseller_catalog_run", {
        "p_run_id": str(run_id),
        "p_missing_ids": sorted(known_source_ids - current_source_ids),
        "p_snapshot_sha256": snapshot_sha,
        "p_complete": True,
    })
    summary = {
        "ingest": ingest,
        "media": results,
        "finalize": finalize,
        "listed": sum(1 for r in results if r.get("status") == "Listed"),
        "kept_hidden": sum(1 for r in results if r.get("status") != "Listed"),
    }
    ok = summary["kept_hidden"] == 0 and not any("warning" in r for r in results)
    return summary, ok
