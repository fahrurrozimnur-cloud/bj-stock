"""Test unit worker (tanpa WhatsApp/Supabase). Jalankan: python -m unittest discover -s tests"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

WORKER_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKER_DIR))

from optimus_worker import config as config_module  # noqa: E402
from optimus_worker.mirror import derive_identity, normalize_snapshot  # noqa: E402
from optimus_worker.sync import (  # noqa: E402
    _classify_change,
    _media_by_product,
    _previous_media_by_product,
    _product_field_digest,
    exclusive_lock,
    media_changed_ids,
    media_to_remember,
    short_report,
)

FIXTURES = WORKER_DIR.parent / "supabase" / "tests" / "fixtures"


def fixture_snapshot() -> dict:
    products = []
    for name in ("optimus-catalog-page-1.json", "optimus-catalog-page-2.json"):
        products += json.loads((FIXTURES / name).read_text(encoding="utf-8"))["products"]
    return {"pagination_complete": True, "product_count": len(products), "products": products}


class NormalizeSnapshotTest(unittest.TestCase):
    def test_fixture_catalog_normalizes(self):
        snapshot = fixture_snapshot()
        rpc_items, media_items = normalize_snapshot(snapshot)
        self.assertEqual(len(rpc_items), snapshot["product_count"])
        for item in rpc_items:
            self.assertFalse(item["name"].upper().startswith("OC"), "penanda OC harus dibuang")
            self.assertIn(item["availability"], ("in stock", "out of stock"))
            self.assertNotIn("image_urls", item, "URL foto WA tidak boleh dikirim ke database")
        visible = [p for p in snapshot["products"] if p["availability"] == "in stock" and not p["is_hidden"]]
        self.assertEqual(len(media_items), len(visible))

    def test_incomplete_snapshot_rejected(self):
        snapshot = fixture_snapshot()
        snapshot["pagination_complete"] = False
        with self.assertRaises(ValueError):
            normalize_snapshot(snapshot)

    def test_duplicate_ids_rejected(self):
        snapshot = fixture_snapshot()
        snapshot["products"].append(dict(snapshot["products"][0]))
        snapshot["product_count"] += 1
        with self.assertRaises(ValueError):
            normalize_snapshot(snapshot)

    def test_identity(self):
        self.assertEqual(derive_identity("OC3196 HP ELITEBOOK 820 G6"), ("HP", "ELITEBOOK 820 G6"))
        self.assertEqual(derive_identity("asus M409D"), ("Asus", "M409D"))


class ChangeClassTest(unittest.TestCase):
    def test_price_and_added(self):
        before = _product_field_digest([{"source_product_id": "1", "effective_price_idr": 100}])
        after = _product_field_digest([
            {"source_product_id": "1", "effective_price_idr": 90},
            {"source_product_id": "2", "effective_price_idr": 50},
        ])
        change, removed, added = _classify_change(before, after)
        self.assertEqual(change, "mixed")
        self.assertEqual(added, ["2"])
        self.assertEqual(removed, [])

    def test_no_base(self):
        self.assertEqual(_classify_change(None, {}), ("none", [], []))


class LockTest(unittest.TestCase):
    def test_second_holder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sync.lock"
            with exclusive_lock(path) as first:
                self.assertTrue(first)
                # Kunci dari proses lain harus ditolak; uji lewat subprocess.
                import subprocess

                code = (
                    "import sys; sys.path.insert(0, %r)\n"
                    "from optimus_worker.sync import exclusive_lock\n"
                    "from pathlib import Path\n"
                    "with exclusive_lock(Path(%r)) as got: print(got)\n"
                ) % (str(WORKER_DIR), str(path))
                out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
                self.assertEqual(out.stdout.strip(), "False")
            with exclusive_lock(path) as again:
                self.assertTrue(again)


class ConfigTest(unittest.TestCase):
    def test_env_file_and_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("SUPABASE_URL=https://x.supabase.co/\nSUPABASE_SECRET_KEY='sb_secret_x'\n"
                           "WA_CATALOG_NUMBER=+62 896-1816-5758\nSYNC_INTERVAL_MINUTES=1\n", encoding="utf-8")
            original = config_module.ENV_FILE
            config_module.ENV_FILE = env
            saved = {k: os.environ.pop(k, None) for k in ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "DATA_DIR")}
            try:
                cfg = config_module.load_config()
            finally:
                config_module.ENV_FILE = original
                for key, value in saved.items():
                    if value is not None:
                        os.environ[key] = value
            self.assertEqual(cfg.supabase_url, "https://x.supabase.co")
            self.assertEqual(cfg.supabase_key, "sb_secret_x")
            self.assertEqual(cfg.catalog_wid, "6289618165758@c.us")
            self.assertEqual(cfg.catalog_numbers, ("6289618165758", "6285601055758"),
                             ".env lama satu nomor tetap membaca kedua katalog Optimus")
            self.assertEqual(cfg.sync_interval_minutes, 5, "interval minimal 5 menit")


class CatalogNumbersTest(unittest.TestCase):
    def test_explicit_list_overrides_defaults(self):
        numbers = config_module.parse_catalog_numbers("+62 811-1, 62822 2,628111", "6289618165758")
        self.assertEqual(numbers, ("628111", "628222"))

    def test_defaults_merge_legacy_number(self):
        self.assertEqual(config_module.parse_catalog_numbers("", "628777"),
                         ("6289618165758", "6285601055758", "628777"))


class MergeCatalogsTest(unittest.TestCase):
    def _page(self, ids, complete=True):
        return {"pagination_complete": complete, "stop_reason": "end_of_catalog", "pages": [],
                "products": [{"source_product_id": i, "name": f"Acer X{i}"} for i in ids]}

    def test_merges_and_tags_number(self):
        from optimus_worker.catalog import merge_catalogs

        merged = merge_catalogs([("628a", self._page(["1", "2"])), ("628b", self._page(["3", "2"]))])
        self.assertTrue(merged["pagination_complete"])
        self.assertEqual([p["source_product_id"] for p in merged["products"]], ["1", "2", "3"])
        self.assertEqual([p["catalog_number"] for p in merged["products"]], ["628a", "628a", "628b"])
        self.assertEqual([c["merged_count"] for c in merged["catalogs"]], [2, 1])

    def test_one_incomplete_catalog_makes_snapshot_incomplete(self):
        from optimus_worker.catalog import merge_catalogs

        merged = merge_catalogs([("628a", self._page(["1"])), ("628b", self._page(["3"], complete=False))])
        self.assertFalse(merged["pagination_complete"])
        with self.assertRaises(ValueError):
            normalize_snapshot({**merged, "product_count": len(merged["products"])})


def make_photo(width: int, height: int, fmt: str = "JPEG", mode: str = "RGB", **save) -> bytes:
    """Foto sintetis bertekstur (gradien + noise) agar lolos validasi dan bisa dikompres."""
    from io import BytesIO

    from PIL import Image

    base = Image.linear_gradient("L").resize((width, height))
    noise = Image.effect_noise((width, height), 60)
    image = Image.merge("RGB", (base, noise, base.transpose(Image.Transpose.FLIP_LEFT_RIGHT)))
    if mode != "RGB":
        image = image.convert(mode)
    out = BytesIO()
    image.save(out, fmt, **save)
    return out.getvalue()


def open_image(body: bytes):
    from io import BytesIO

    from PIL import Image

    image = Image.open(BytesIO(body))
    image.load()
    return image


class OptimizePhotoTest(unittest.TestCase):
    def test_large_photo_becomes_smaller_webp_within_max_edge(self):
        from optimus_worker.mirror import PHOTO_MAX_EDGE, decode_and_validate, optimize_photo

        original = make_photo(1200, 1600, quality=95)
        optimized = optimize_photo(original)
        image = open_image(optimized)
        self.assertEqual(image.format, "WEBP")
        self.assertEqual(optimized[:4], b"RIFF")
        self.assertEqual(optimized[8:12], b"WEBP")
        self.assertEqual(max(image.size), PHOTO_MAX_EDGE)
        self.assertEqual(image.size, (960, 1280), "rasio 3:4 dipertahankan")
        self.assertLess(len(optimized), len(original))
        decode_and_validate(optimized)

    def test_small_photo_is_not_upscaled(self):
        from optimus_worker.mirror import optimize_photo

        self.assertEqual(open_image(optimize_photo(make_photo(640, 480))).size, (640, 480))

    def test_output_is_deterministic(self):
        from optimus_worker.mirror import optimize_photo

        original = make_photo(1200, 1600)
        self.assertEqual(optimize_photo(original), optimize_photo(original),
                         "path <pos>-<sha256> harus stabil antar sync")

    def test_exif_orientation_applied_and_metadata_dropped(self):
        from PIL import Image

        from optimus_worker.mirror import optimize_photo

        exif = Image.Exif()
        exif[0x0112] = 6  # Orientation: rotate 90 CW
        exif[0x010F] = "PhoneMaker"  # Make
        optimized = open_image(optimize_photo(make_photo(1600, 1200, exif=exif.tobytes())))
        self.assertEqual(optimized.size, (960, 1280), "foto landscape ber-EXIF rotate tampil tegak")
        self.assertEqual(len(optimized.getexif()), 0, "metadata EXIF dibuang")

    def test_transparent_png_gets_white_background(self):
        from io import BytesIO

        from PIL import Image

        from optimus_worker.mirror import optimize_photo

        image = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
        image.paste((200, 30, 30, 255), (100, 100, 300, 200))
        out = BytesIO()
        image.save(out, "PNG")
        optimized = open_image(optimize_photo(out.getvalue())).convert("RGB")
        self.assertEqual(optimized.mode, "RGB")
        corner = optimized.getpixel((5, 5))
        self.assertTrue(all(channel > 240 for channel in corner), f"latar transparan jadi putih, dapat {corner}")


class FakeSupabase:
    """Pengganti klien Supabase untuk mirror_unit: satu unit, satu set foto terpilih."""

    def __init__(self, photos: list[dict], *, selected: bool = True):
        self.id_set = "11111111-2222-3333-4444-555555555555"
        self.selected = selected
        self.photos = {photo["position"]: dict(photo) for photo in photos}
        self.uploads: list[tuple[str, bytes, str]] = []
        self.rpcs: list[tuple[str, dict]] = []
        self.patches: list[tuple[str, dict]] = []

    def get(self, path: str, timeout: float = 30):
        if path.startswith("/rest/v1/unit_photo_sets"):
            if "is_selected=eq.true" in path and not self.selected:
                return []
            return [{"id_set": self.id_set, "is_selected": self.selected, "deletion_pending": False}]
        if path.startswith("/rest/v1/unit_photos"):
            return [dict(photo) for _, photo in sorted(self.photos.items())]
        raise AssertionError(f"GET tak terduga: {path}")

    def rpc(self, name: str, payload: dict):
        self.rpcs.append((name, payload))
        if name == "commit_reseller_photo":
            self.photos[payload["p_position"]] = {"position": payload["p_position"],
                                                  "content_type": payload["p_content_type"]}
        return {"ok": True}

    def patch(self, path: str, payload: dict) -> None:
        if path == f"/rest/v1/unit_photo_sets?id_set=eq.{self.id_set}" and payload.get("is_selected") is True:
            self.patches.append((path, payload))
            self.selected = True
            return
        raise AssertionError(f"PATCH tak terduga: {path}")

    def upload(self, path: str, body: bytes, content_type: str) -> str:
        self.uploads.append((path, body, content_type))
        return f"https://x.supabase.co/storage/v1/object/public/unit-photos/{path}"


class MirrorUnitPhotoTest(unittest.TestCase):
    ITEM = {"source_product_id": "123", "image_urls": ["https://wa/1", "https://wa/2"]}

    def _run(self, db: FakeSupabase, *, reuse_complete: bool, item: dict | None = None) -> dict:
        from unittest import mock

        from optimus_worker import mirror

        original = make_photo(1200, 1600, quality=95)
        with mock.patch.object(mirror, "fetch_image", return_value=(original, "image/jpeg")):
            return mirror.mirror_unit(db, dict(item or self.ITEM), reuse_complete=reuse_complete)

    def test_single_photo_set_is_selected_then_reused(self):
        item = {"source_product_id": "123", "image_urls": ["https://wa/1"]}
        db = FakeSupabase([], selected=False)
        first = self._run(db, reuse_complete=False, item=item)
        self.assertEqual(first["photos"], 1)
        self.assertEqual(len(db.patches), 1, "set 1 foto harus dipilih agar fotonya tampil di katalog")
        self.assertTrue(db.selected)
        second = self._run(db, reuse_complete=True, item=item)
        self.assertTrue(second.get("reused"), "setelah terpilih, sync berikutnya tidak mengunggah ulang")
        self.assertEqual(len(db.uploads), 1)

    def test_already_selected_partial_set_is_not_reselected(self):
        db = FakeSupabase([])
        self._run(db, reuse_complete=False)
        self.assertEqual(db.patches, [])
        self.assertNotIn("select_unit_photo_set", [name for name, _ in db.rpcs])

    def test_uploads_optimized_webp_with_canonical_path(self):
        import hashlib

        db = FakeSupabase([])
        result = self._run(db, reuse_complete=False)
        self.assertEqual(result["photos"], 2)
        self.assertEqual(len(db.uploads), 2)
        for position, (path, body, content_type) in enumerate(db.uploads, start=1):
            self.assertEqual(content_type, "image/webp")
            self.assertRegex(path, rf"^RS-OPT-123/{db.id_set}/{position}-[0-9a-f]{{64}}\.webp$")
            self.assertLessEqual(max(open_image(body).size), 1280)
        commits = [payload for name, payload in db.rpcs if name == "commit_reseller_photo"]
        self.assertEqual([c["p_content_type"] for c in commits], ["image/webp", "image/webp"])
        for commit, (path, body, _) in zip(commits, db.uploads):
            self.assertEqual(commit["p_storage_path"], path)
            self.assertEqual(commit["p_byte_size"], len(body))
            self.assertEqual(commit["p_checksum"], hashlib.sha256(body).hexdigest(),
                             "checksum = sha256 file yang diunggah")
            self.assertIn(commit["p_checksum"], path)

    def test_existing_jpeg_set_is_kept_when_photos_unchanged(self):
        db = FakeSupabase([{"position": 1, "content_type": "image/jpeg"},
                           {"position": 2, "content_type": "image/jpeg"}])
        result = self._run(db, reuse_complete=True)
        self.assertTrue(result.get("reused"), "foto lama (JPEG) dibiarkan: keputusan Owner 2026-12-18")
        self.assertEqual(db.uploads, [])

    def test_changed_product_is_uploaded_as_webp_even_with_healthy_set(self):
        db = FakeSupabase([{"position": 1, "content_type": "image/jpeg"},
                           {"position": 2, "content_type": "image/jpeg"}])
        result = self._run(db, reuse_complete=False)
        self.assertNotIn("reused", result)
        self.assertEqual([content_type for _, _, content_type in db.uploads], ["image/webp", "image/webp"])


class MediaChangeTest(unittest.TestCase):
    PRODUCTS = [{"source_product_id": "A", "image_hashes": ["a1", "a2"]},
                {"source_product_id": "B", "image_hashes": ["b1"]}]

    def test_only_new_or_changed_products(self):
        previous = _media_by_product(self.PRODUCTS)
        current = _media_by_product([{"source_product_id": "A", "image_hashes": ["a1", "a2"]},
                                     {"source_product_id": "B", "image_hashes": ["b1", "b2"]},
                                     {"source_product_id": "C", "image_hashes": ["c1"]}])
        self.assertEqual(media_changed_ids(current, previous), {"B", "C"})

    def test_photo_order_change_counts_as_changed(self):
        previous = _media_by_product(self.PRODUCTS)
        current = _media_by_product([{"source_product_id": "A", "image_hashes": ["a2", "a1"]},
                                     {"source_product_id": "B", "image_hashes": ["b1"]}])
        self.assertEqual(media_changed_ids(current, previous), {"A"}, "foto utama ikut urutan WA")

    def test_state_map_preferred_over_history(self):
        state = {"media_by_product": _media_by_product(self.PRODUCTS)}
        history = {"field_digest": {"A": {"image_hashes": ["lain"]}}}
        self.assertEqual(_previous_media_by_product(state, history), state["media_by_product"])

    def test_history_digest_fallback_for_first_run_after_update(self):
        history = {"field_digest": _product_field_digest(self.PRODUCTS)}
        previous = _previous_media_by_product({"media_sha256": "lama"}, history)
        self.assertEqual(previous, _media_by_product(self.PRODUCTS))
        self.assertEqual(media_changed_ids(_media_by_product(self.PRODUCTS), previous), set())

    def test_no_baseline_changes_nothing(self):
        self.assertIsNone(_previous_media_by_product({}, None))
        self.assertEqual(media_changed_ids(_media_by_product(self.PRODUCTS), None), set(),
                         "tanpa pembanding, foto yang sudah tampil tidak diunggah ulang")

    def test_failed_or_warned_products_are_not_remembered(self):
        current = _media_by_product(self.PRODUCTS + [{"source_product_id": "C", "image_hashes": ["c1"]}])
        results = [{"unit": "RS-OPT-A", "status": "Listed"},
                   {"unit": "RS-OPT-B", "status": "Listed", "kept": True, "warning": "HTTPError: 500"},
                   {"unit": "RS-OPT-C", "status": "Delisted", "error": "x"}]
        self.assertEqual(set(media_to_remember(current, results)), {"A"})


class RunMirrorReuseTest(unittest.TestCase):
    def test_reuse_is_decided_per_product(self):
        from types import SimpleNamespace
        from unittest import mock

        from optimus_worker import mirror

        items = [{"source_product_id": "A"}, {"source_product_id": "B"}]
        calls: dict[str, bool] = {}

        def fake_mirror_unit(db, item, *, reuse_complete=False):
            calls[item["source_product_id"]] = reuse_complete
            return {"unit": f"RS-OPT-{item['source_product_id']}", "status": "Listed"}

        fake_db = mock.Mock()
        fake_db.rpc.return_value = {}
        with mock.patch.object(mirror, "normalize_snapshot", return_value=(items, items)), \
                mock.patch.object(mirror, "Supabase", return_value=fake_db), \
                mock.patch.object(mirror, "fetch_known_source_ids", return_value=set()), \
                mock.patch.object(mirror, "mirror_unit", side_effect=fake_mirror_unit):
            summary, ok = mirror.run_mirror(SimpleNamespace(source_code="optimus"),
                                            {"products": [], "snapshot_sha256": "s"},
                                            media_changed_ids={"B"})
        self.assertTrue(ok)
        self.assertEqual(calls, {"A": True, "B": False}, "hanya B (berubah) yang diunggah ulang")


class RunOnceMediaTest(unittest.TestCase):
    """run_once dengan browser/katalog/mirror palsu: urutan run worker lama -> baru."""

    def _cfg(self, data_dir: Path):
        from types import SimpleNamespace

        return SimpleNamespace(
            data_dir=data_dir, snapshot_file=data_dir / "optimus-catalog-live.json",
            state_file=data_dir / "optimus_sync_state.json", history_file=data_dir / "optimus_history.jsonl",
            lock_file=data_dir / "optimus_sync.lock", require_supabase=lambda: None)

    def _run(self, cfg, products, results):
        from unittest import mock

        from optimus_worker import sync

        def fake_fetch(_cfg):
            cfg.snapshot_file.write_text(json.dumps({
                "snapshot_sha256": json.dumps(products, sort_keys=True), "generated_at": "t",
                "product_count": len(products), "pagination_complete": True, "products": products}),
                encoding="utf-8")
            return {"pagination_complete": True}

        seen = {}

        def fake_run_mirror(_cfg, _snapshot, *, reuse_complete=False, media_changed_ids=None):
            seen["ids"] = set(media_changed_ids)
            return {"media": results, "listed": len(products), "kept_hidden": 0}, True

        with mock.patch.object(sync.browser, "ensure_session"), \
                mock.patch.object(sync.catalog, "fetch_catalog", side_effect=fake_fetch), \
                mock.patch.object(sync.mirror, "run_mirror", side_effect=fake_run_mirror):
            summary, ok = sync.run_once(cfg)
        self.assertTrue(ok)
        return seen["ids"], summary

    def test_old_worker_history_then_state_map(self):
        old = [{"source_product_id": "A", "image_hashes": ["a1"]},
               {"source_product_id": "B", "image_hashes": ["b1"]}]
        new = [{"source_product_id": "A", "image_hashes": ["a1"]},
               {"source_product_id": "B", "image_hashes": ["b2"]},
               {"source_product_id": "C", "image_hashes": ["c1"]}]
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(Path(tmp))
            # Jejak worker versi lama: state tanpa media_by_product + baris riwayat terakhir.
            cfg.state_file.write_text(json.dumps({"media_sha256": "lama"}), encoding="utf-8")
            cfg.history_file.write_text(json.dumps({"field_digest": _product_field_digest(old)}) + "\n",
                                        encoding="utf-8")
            listed = [{"unit": "RS-OPT-A", "status": "Listed"}, {"unit": "RS-OPT-B", "status": "Listed"},
                      {"unit": "RS-OPT-C", "status": "Listed", "kept": True, "warning": "HTTPError: 500"}]
            ids, summary = self._run(cfg, new, listed)
            self.assertEqual(ids, {"B", "C"}, "A tidak berubah: fotonya tidak diunggah ulang")
            self.assertEqual(summary["media_changed_products"], 2)
            # Run berikutnya, katalog sama: hanya C (yang tadi gagal) dicoba lagi.
            ids, _ = self._run(cfg, new, [dict(r, status="Listed") for r in listed[:2]]
                               + [{"unit": "RS-OPT-C", "status": "Listed"}])
            self.assertEqual(ids, {"C"})
            ids, _ = self._run(cfg, new, [])
            self.assertEqual(ids, set(), "katalog tidak berubah: tidak ada foto diunggah")


class ReportTest(unittest.TestCase):
    def test_short_report_has_no_urls(self):
        text = short_report({"product_count": 3, "listed": 2, "kept_hidden": 1, "changed_vs_previous": True,
                             "media": [{"unit": "RS-OPT-1", "status": "Delisted", "error": "ValueError: x"}]})
        self.assertIn("3 produk", text)
        self.assertNotIn("http", text)


if __name__ == "__main__":
    unittest.main()
