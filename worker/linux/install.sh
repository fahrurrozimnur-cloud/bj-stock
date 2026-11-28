#!/usr/bin/env bash
# Optimus Catalog Worker - instalasi Linux (Ubuntu/Debian).
# Pakai:  bash linux/install.sh            (laptop dengan desktop)
#         bash linux/install.sh --headless (server tanpa layar: pakai Xvfb)
set -euo pipefail
cd "$(dirname "$0")/.."
HEADLESS=0; [ "${1:-}" = "--headless" ] && HEADLESS=1

if ! command -v python3 >/dev/null || ! python3 -c 'import venv' 2>/dev/null; then
  sudo apt-get update && sudo apt-get install -y python3 python3-venv
fi
if ! command -v google-chrome >/dev/null && ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null; then
  echo "Chrome/Chromium belum ada. Pasang salah satu, mis: sudo apt-get install -y chromium" >&2
fi
[ "$HEADLESS" = 1 ] && ! command -v xvfb-run >/dev/null && sudo apt-get install -y xvfb

python3 -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt
[ -f .env ] || { cp .env.example .env; chmod 600 .env; echo "Isi SUPABASE_SECRET_KEY di $(pwd)/.env"; }

UNIT_DIR="$HOME/.config/systemd/user"; mkdir -p "$UNIT_DIR"
if [ "$HEADLESS" = 1 ]; then
  EXEC="/usr/bin/xvfb-run -a --server-args=\"-screen 0 1280x900x24\" $(pwd)/.venv/bin/python -m optimus_worker loop"
else
  EXEC="$(pwd)/.venv/bin/python -m optimus_worker loop"
fi
cat > "$UNIT_DIR/optimus-worker.service" <<UNIT
[Unit]
Description=Optimus catalog worker (WhatsApp -> Supabase)
After=network-online.target

[Service]
WorkingDirectory=$(pwd)
ExecStart=$EXEC
Restart=always
RestartSec=60

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload || true
echo
echo "Selesai. Langkah berikutnya:"
echo "  1) isi .env  2) login WA: .venv/bin/python -m optimus_worker login$([ "$HEADLESS" = 1 ] && echo ' --qr-file  (jalankan lewat: xvfb-run -a ...)')"
echo "  3) tes:      .venv/bin/python -m optimus_worker run-once"
echo "  4) otomatis: systemctl --user enable --now optimus-worker && loginctl enable-linger \$USER"
