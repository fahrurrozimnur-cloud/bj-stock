"""Ambil katalog WhatsApp Business lengkap dari sesi WA Web yang sudah login.

Port dari fetch_optimus_catalog.py (bj-stock-worker). Hanya memanggil bridge
katalog WA; tidak membaca chat/kontak/pesan. URL foto (bertanda tangan, cepat
kedaluwarsa) disimpan di snapshot lokal dan tidak pernah dicetak ke log.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone

from .browser import cdp_call, whatsapp_targets
from .config import Config

EXPRESSION = r"""(async () => {
  const target = '__TARGET__';
  if (typeof window.require !== 'function') throw new Error('WA module loader unavailable');
  const bridge = window.require('WAWebBizProductCatalogBridge');
  const wid = window.require('WAWebWidFactory').createWid(target);
  if (!bridge || typeof bridge.queryCatalog !== 'function') throw new Error('queryCatalog unavailable');

  const chooseUrl = variants => {
    if (!Array.isArray(variants)) return null;
    const urls = variants.map(v => typeof v === 'string' ? v : v && v.value).filter(Boolean);
    return urls.length ? urls[urls.length - 1] : null;
  };
  const amount = value => {
    if (value == null || value === '') return null;
    const n = Number(value);
    if (!Number.isSafeInteger(n) || n < 0 || n % 1000 !== 0) {
      throw new Error('invalid amount1000: ' + String(value));
    }
    return n / 1000;
  };

  const products = [];
  const ids = new Set();
  const cursors = new Set();
  const pages = [];
  let cursor;
  let complete = false;
  let stopReason = '';

  for (let page = 1; page <= 50; page++) {
    const raw = await bridge.queryCatalog(
      wid, cursor, 100, 600, 600, undefined, true, undefined, undefined, undefined
    );
    const rows = Array.isArray(raw && raw.data) ? raw.data : [];
    const next = raw && raw.paging && raw.paging.cursors && raw.paging.cursors.after || '';
    pages.push({page, count: rows.length, has_next: Boolean(next)});

    for (const item of rows) {
      if (!item || !item.id) throw new Error('catalog item missing authoritative id');
      if (ids.has(item.id)) throw new Error('duplicate product id across pages: ' + item.id);
      ids.add(item.id);
      const listPrice = amount(item.price);
      const salePrice = amount(item.sale_price);
      const mainPhoto = chooseUrl(item.image_cdn_urls);
      const extraPhotos = Array.isArray(item.additional_image_cdn_urls)
        ? item.additional_image_cdn_urls.map(chooseUrl).filter(Boolean)
        : [];
      products.push({
        source_product_id: String(item.id),
        retailer_id: String(item.retailer_id || ''),
        name: String(item.name || ''),
        description: String(item.description || ''),
        currency: String(item.currency || ''),
        list_price_idr: listPrice,
        sale_price_idr: salePrice && salePrice > 0 ? salePrice : null,
        effective_price_idr: salePrice && salePrice > 0 ? salePrice : listPrice,
        availability: String(item.availability || ''),
        max_available: item.max_available == null ? null : Number(item.max_available),
        is_hidden: Boolean(item.is_hidden),
        is_sanctioned: Boolean(item.is_sanctioned),
        image_hashes: Array.isArray(item.image_hashes_for_whatsapp)
          ? item.image_hashes_for_whatsapp.map(String) : [],
        image_urls: [mainPhoto, ...extraPhotos].filter(Boolean),
      });
    }

    if (!next) {
      complete = true;
      stopReason = 'end_of_catalog';
      break;
    }
    if (cursors.has(next)) throw new Error('pagination cursor loop detected');
    cursors.add(next);
    cursor = next;
    if (rows.length === 0) throw new Error('empty page advertised a next cursor');
  }
  if (!complete) stopReason = 'page_limit';
  return {
    source: 'whatsapp_web_internal_catalog_bridge',
    target: 'optimus-admin',
    pagination_complete: complete,
    stop_reason: stopReason,
    pages,
    products,
  };
})()"""


def merge_catalogs(catalogs: list[tuple[str, dict]]) -> dict:
    """Gabungkan katalog beberapa nomor menjadi satu snapshot.

    Lengkap hanya bila SEMUA katalog lengkap: snapshot tidak lengkap tidak pernah
    di-mirror, sehingga gangguan pada satu nomor tidak menyembunyikan produk nomor lain.
    ID produk WA unik global; bila produk yang sama muncul dua kali, yang pertama dipakai.
    """
    products: list[dict] = []
    seen: set[str] = set()
    sources = []
    complete = True
    for number, value in catalogs:
        if not isinstance(value, dict):
            raise RuntimeError(f"catalog bridge returned no structured value for {number}")
        rows = value.get("products")
        if not isinstance(rows, list):
            raise RuntimeError(f"catalog products are not a list for {number}")
        number_complete = value.get("pagination_complete") is True
        complete = complete and number_complete
        added = 0
        for product in rows:
            source_id = str(product.get("source_product_id") or "")
            if source_id in seen:
                continue
            seen.add(source_id)
            products.append({**product, "catalog_number": number})
            added += 1
        sources.append({"catalog_number": number, "pagination_complete": number_complete,
                        "stop_reason": value.get("stop_reason"), "pages": value.get("pages"),
                        "product_count": len(rows), "merged_count": added})
    return {
        "source": "whatsapp_web_internal_catalog_bridge",
        "target": "optimus-admin",
        "pagination_complete": complete,
        "catalogs": sources,
        "products": products,
    }


def fetch_catalog(cfg: Config) -> dict:
    """Baca katalog semua nomor, simpan snapshot gabungan ke DATA_DIR, kembalikan ringkasan (tanpa URL)."""
    from websockets.sync.client import connect

    pages = whatsapp_targets(cfg)
    if not pages:
        raise RuntimeError(f"tidak ada tab WhatsApp di CDP port {cfg.cdp_port}")
    target = next((p for p in pages if "/catalog/" in (p.get("url") or "")), pages[0])
    catalogs: list[tuple[str, dict]] = []
    with connect(target["webSocketDebuggerUrl"], max_size=None, open_timeout=10, close_timeout=5) as ws:
        for index, number in enumerate(cfg.catalog_numbers, start=1):
            expression = EXPRESSION.replace("__TARGET__", f"{number}@c.us")
            try:
                result = cdp_call(ws, index, "Runtime.evaluate",
                                  {"expression": expression, "awaitPromise": True, "returnByValue": True})
            except Exception as error:
                raise RuntimeError(f"katalog {number} gagal dibaca: {str(error)[:200]}") from error
            catalogs.append((number, result.get("result", {}).get("value")))
    value = merge_catalogs(catalogs)
    products = value["products"]

    # URL media WhatsApp bertanda tangan bisa berganti walau produk & foto sama;
    # keluarkan dari hash bisnis. image_hashes tetap menangkap perubahan foto.
    stable_products = [{k: v for k, v in product.items() if k != "image_urls"} for product in products]
    canonical = json.dumps(stable_products, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    snapshot = {
        **value,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "product_count": len(products),
        "snapshot_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
    }
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    tmp = cfg.snapshot_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, cfg.snapshot_file)
    try:
        os.chmod(cfg.snapshot_file, 0o600)
    except OSError:
        pass

    available = [p for p in products if p["availability"] == "in stock" and not p["is_hidden"]]
    return {
        "pagination_complete": snapshot["pagination_complete"],
        "catalogs": [{k: c[k] for k in ("catalog_number", "pagination_complete", "product_count")}
                     for c in value["catalogs"]],
        "product_count": len(products),
        "publicly_available_count": len(available),
        "snapshot_sha256": snapshot["snapshot_sha256"],
    }
