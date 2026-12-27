#!/usr/bin/env bash
# Menjalankan bot.py di HP: bangun jembatan CDP ke Chrome HP, lalu jalankan
# bot di dalam Ubuntu (proot-distro) dengan Playwright.
#
# Contoh:
#   bash android/start-phone.sh --network instagram --max-tasks 1 --delay-min 5 --delay-max 10
#   bash android/start-phone.sh --inspect
#   bash android/start-phone.sh --network all --delay-min 5 --delay-max 10
# Semua argumen diteruskan ke bot.py. Berhenti dengan Ctrl+C.
set -uo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

# Cegah Android membunuh Termux saat layar mati (butuh paket termux-api;
# kalau tidak ada, abaikan saja).
termux-wake-lock >/dev/null 2>&1 || true

if [ ! -x "$REPO_DIR/.venv-ubuntu/bin/python" ]; then
  echo "Playwright belum terpasang. Jalankan dulu: bash android/setup-termux.sh" >&2
  exit 1
fi

if ! bash "$REPO_DIR/android/check-cdp.sh"; then
  echo "Jembatan CDP belum beres, bot tidak dijalankan." >&2
  exit 1
fi

echo "==> Menjalankan bot di Ubuntu (proot) -> Chrome HP via CDP 127.0.0.1:9222"
echo "    Argumen bot.py: $*"
echo "    Berhenti: Ctrl+C"
exec proot-distro login --bind "$REPO_DIR:/root/pr-social-bot" ubuntu -- \
  bash -lc 'cd /root/pr-social-bot && exec .venv-ubuntu/bin/python bot.py --cdp http://127.0.0.1:9222 "$@"' \
  bash "$@"
