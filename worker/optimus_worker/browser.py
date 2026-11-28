"""Browser WhatsApp Web khusus worker (Chrome/Edge di Windows, Chromium/Chrome di Linux).

Port lintas-platform dari wa_session_keepalive.sh + wa_whatsapp_bridge_ready.py
(bj-stock-worker). Browser memakai profil terpisah di DATA_DIR sehingga tidak
mengganggu browser harian, dan dikendalikan lewat Chrome DevTools Protocol (CDP)
yang hanya mendengarkan di 127.0.0.1.

Hanya katalog yang dibaca: worker tidak pernah membuka chat, kontak, atau pesan.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .config import Config

log = logging.getLogger("optimus_worker.browser")


# ---------------------------------------------------------------- CDP helpers
def _get_json(url: str, timeout: float = 5, method: str = "GET"):
    request = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b"null")


def cdp_ready(cfg: Config) -> bool:
    try:
        _get_json(f"{cfg.cdp_base}/json/version", timeout=3)
        return True
    except Exception:
        return False


def page_targets(cfg: Config) -> list[dict]:
    try:
        targets = _get_json(f"{cfg.cdp_base}/json/list", timeout=5)
    except Exception:
        return []
    return [t for t in targets or [] if t.get("type") == "page"]


def whatsapp_targets(cfg: Config) -> list[dict]:
    return [t for t in page_targets(cfg) if "web.whatsapp.com" in (t.get("url") or "")]


def cdp_call(ws, message_id: int, method: str, params: dict, timeout: float = 120) -> dict:
    ws.send(json.dumps({"id": message_id, "method": method, "params": params}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        message = json.loads(ws.recv(timeout=max(0.1, deadline - time.monotonic())))
        if message.get("id") != message_id:
            continue
        if "error" in message:
            raise RuntimeError(message["error"])
        result = message.get("result", {})
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result
    raise TimeoutError(method)


# Probe baca-saja: query katalog 1 item lewat bridge resmi WA Web. Bernilai true
# hanya bila fetch katalog penuh juga akan berhasil (modul JS sudah termuat DAN
# store katalog sudah sinkron), bukan sekadar "ada tab WhatsApp".
_PROBE_EXPRESSION = r"""(async () => {
  const target = '__TARGET__';
  if (typeof window.require !== 'function') return false;
  let bridge, wid;
  try {
    bridge = window.require('WAWebBizProductCatalogBridge');
    wid = window.require('WAWebWidFactory').createWid(target);
  } catch (e) { return false; }
  if (!bridge || typeof bridge.queryCatalog !== 'function') return false;
  try {
    await bridge.queryCatalog(wid, undefined, 1, 600, 600, undefined, true,
                              undefined, undefined, undefined);
    return true;
  } catch (e) { return false; }
})()"""

# Status login WhatsApp Web tanpa membaca isi chat: hanya cek apakah modul app
# sudah termuat (artinya QR sudah dipindai dan sesi aktif).
_LOGGED_IN_EXPRESSION = r"""(() => {
  try {
    return typeof window.require === 'function'
      && !!window.require('WAWebBizProductCatalogBridge');
  } catch (e) { return false; }
})()"""


def _evaluate(cfg: Config, expression: str, timeout: float = 10):
    from websockets.sync.client import connect

    targets = whatsapp_targets(cfg)
    if not targets or not targets[0].get("webSocketDebuggerUrl"):
        return None
    with connect(targets[0]["webSocketDebuggerUrl"], open_timeout=5, close_timeout=3, max_size=None) as ws:
        result = cdp_call(ws, 1, "Runtime.evaluate",
                          {"expression": expression, "awaitPromise": True, "returnByValue": True},
                          timeout=timeout)
    return result.get("result", {}).get("value")


def save_screenshot(cfg: Config, path: Path) -> bool:
    """Simpan screenshot tab WhatsApp (dipakai untuk scan QR di server tanpa layar)."""
    import base64

    from websockets.sync.client import connect

    targets = whatsapp_targets(cfg)
    if not targets or not targets[0].get("webSocketDebuggerUrl"):
        return False
    try:
        with connect(targets[0]["webSocketDebuggerUrl"], open_timeout=5, close_timeout=3, max_size=None) as ws:
            result = cdp_call(ws, 1, "Page.captureScreenshot", {"format": "png"}, timeout=15)
        path.write_bytes(base64.b64decode(result["data"]))
        return True
    except Exception:
        return False


def bridge_ready(cfg: Config) -> bool:
    try:
        expression = _PROBE_EXPRESSION.replace("__TARGET__", cfg.catalog_wid)
        return _evaluate(cfg, expression, timeout=15) is True
    except Exception:
        return False


def logged_in(cfg: Config) -> bool:
    try:
        return _evaluate(cfg, _LOGGED_IN_EXPRESSION) is True
    except Exception:
        return False


# ------------------------------------------------------------ browser process
def find_browser(cfg: Config) -> str:
    if cfg.browser_path:
        if Path(cfg.browser_path).exists():
            return cfg.browser_path
        raise RuntimeError(f"BROWSER_PATH tidak ditemukan: {cfg.browser_path}")
    candidates: list[str] = []
    if sys.platform == "win32":
        for base in filter(None, (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"),
                                  os.environ.get("LOCALAPPDATA"))):
            candidates += [
                str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
            ]
    elif sys.platform == "darwin":
        candidates += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
            found = shutil.which(name)
            if found:
                candidates.append(found)
        candidates.append("/snap/bin/chromium")
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("Chrome/Edge/Chromium tidak ditemukan. Pasang Google Chrome atau isi BROWSER_PATH di .env")


def launch_browser(cfg: Config, url: str) -> None:
    exe = find_browser(cfg)
    cfg.profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        exe,
        f"--user-data-dir={cfg.profile_dir}",
        f"--remote-debugging-port={cfg.cdp_port}",
        f"--remote-allow-origins=http://127.0.0.1:{cfg.cdp_port}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate",
        "--disable-session-crashed-bubble",
        "--window-size=1280,900",
    ]
    if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
        # Chromium menolak jalan sebagai root tanpa flag ini (umum di VPS/cloud VM).
        args.append("--no-sandbox")
    args.append(url)
    log.info("Membuka browser %s di CDP port %s", Path(exe).name, cfg.cdp_port)
    kwargs: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(args, **kwargs)  # noqa: S603 — executable path is resolved above
    (cfg.data_dir / "browser_started_at").write_text(str(time.time()), encoding="utf-8")
    for _ in range(60):
        if cdp_ready(cfg):
            return
        time.sleep(0.5)
    raise RuntimeError(f"Browser tidak membuka CDP port {cfg.cdp_port}. Tutup jendela browser worker lalu coba lagi.")


def close_browser(cfg: Config) -> None:
    """Tutup browser worker lewat CDP (lintas-platform, tanpa kill proses)."""
    from websockets.sync.client import connect

    try:
        version = _get_json(f"{cfg.cdp_base}/json/version", timeout=3)
        with connect(version["webSocketDebuggerUrl"], open_timeout=5, close_timeout=3) as ws:
            ws.send(json.dumps({"id": 1, "method": "Browser.close"}))
    except Exception:
        pass
    for _ in range(20):
        if not cdp_ready(cfg):
            return
        time.sleep(0.5)


def browser_age_hours(cfg: Config) -> float | None:
    try:
        started = float((cfg.data_dir / "browser_started_at").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return (time.time() - started) / 3600


def _navigate_existing_tab(cfg: Config) -> str | None:
    from websockets.sync.client import connect

    pages = page_targets(cfg)
    wa_pages = [t for t in pages if "web.whatsapp.com" in (t.get("url") or "")]
    chosen = (wa_pages or pages or [None])[0]
    if not chosen or not chosen.get("webSocketDebuggerUrl"):
        return None
    with connect(chosen["webSocketDebuggerUrl"], open_timeout=5, close_timeout=3) as ws:
        cdp_call(ws, 1, "Page.navigate", {"url": cfg.catalog_url}, timeout=15)
    return chosen.get("id")


def _close_other_whatsapp_tabs(cfg: Config, keep: str) -> None:
    for target in whatsapp_targets(cfg):
        if target.get("id") != keep:
            try:
                urllib.request.urlopen(f"{cfg.cdp_base}/json/close/{target['id']}", timeout=5).read()
            except Exception:
                pass


def ensure_session(cfg: Config, wait_seconds: float = 90) -> None:
    """Pastikan browser hidup, ada tab WhatsApp, dan bridge katalog siap.

    Raise RuntimeError dengan pesan jelas bila sesi belum login (perlu scan QR).
    """
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    if not cdp_ready(cfg):
        launch_browser(cfg, cfg.catalog_url)
    if whatsapp_targets(cfg) and bridge_ready(cfg):
        return
    log.info("Tab WhatsApp belum siap; membuka %s", cfg.catalog_url)
    try:
        kept = _navigate_existing_tab(cfg)
    except Exception:
        kept = None
    if kept:
        _close_other_whatsapp_tabs(cfg, kept)
    else:
        try:
            _get_json(f"{cfg.cdp_base}/json/new?{cfg.catalog_url}", timeout=8, method="PUT")
        except Exception:
            pass
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if whatsapp_targets(cfg) and bridge_ready(cfg):
            return
        time.sleep(2)
    if not logged_in(cfg):
        raise RuntimeError(
            "WhatsApp Web belum login di browser worker. Jalankan '2-login-whatsapp' lalu scan QR."
        )
    raise RuntimeError("Katalog WhatsApp belum bisa dibaca (bridge belum siap). Coba lagi beberapa menit.")
