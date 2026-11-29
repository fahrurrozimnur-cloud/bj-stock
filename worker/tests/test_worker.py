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
from optimus_worker.sync import _classify_change, _product_field_digest, exclusive_lock, short_report  # noqa: E402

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


class ReportTest(unittest.TestCase):
    def test_short_report_has_no_urls(self):
        text = short_report({"product_count": 3, "listed": 2, "kept_hidden": 1, "changed_vs_previous": True,
                             "media": [{"unit": "RS-OPT-1", "status": "Delisted", "error": "ValueError: x"}]})
        self.assertIn("3 produk", text)
        self.assertNotIn("http", text)


if __name__ == "__main__":
    unittest.main()
