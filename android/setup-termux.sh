#!/usr/bin/env bash
# Install sekali saja di Termux: android-tools (adb), proot-distro + Ubuntu,
# lalu Python + Playwright di dalam Ubuntu.
# Jalankan dari folder repo:  bash android/setup-termux.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

echo "==> [1/4] Memasang paket Termux (adb, git, curl, proot-distro)..."
pkg update -y
pkg install -y android-tools curl git proot-distro

echo "==> [2/4] Memasang Ubuntu di proot-distro (unduhan besar, sekali saja)..."
if proot-distro login ubuntu -- true 2>/dev/null; then
  echo "    Ubuntu sudah terpasang, dilewati."
else
  proot-distro install ubuntu
fi

echo "==> [3/4] Memasang Python di dalam Ubuntu..."
echo "==> [4/4] Memasang Playwright ke .venv-ubuntu ..."
# Folder repo di-bind ke /root/pr-social-bot di dalam Ubuntu, jadi venv dan
# debug_logs tersimpan di folder repo yang sama di Termux.
# Browser Playwright TIDAK diunduh: bot menyambung ke Chrome HP lewat CDP.
proot-distro login --bind "$REPO_DIR:/root/pr-social-bot" ubuntu -- bash -lc '
  set -e
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y python3 python3-venv python3-pip ca-certificates curl
  cd /root/pr-social-bot
  python3 -m venv .venv-ubuntu
  .venv-ubuntu/bin/pip install --upgrade pip
  .venv-ubuntu/bin/pip install -r requirements.txt
  .venv-ubuntu/bin/python -c "from playwright.sync_api import sync_playwright; print(\"Playwright OK\")"
'

echo
echo "Selesai. Langkah berikutnya:"
echo "  1. Login pr.social + akun sosial di Chrome HP, aktifkan Desktop site."
echo "  2. Nyalakan Wireless debugging, catat port connect-nya."
echo "  3. bash android/check-cdp.sh"
echo "  4. bash android/start-phone.sh --network instagram --max-tasks 1 --delay-min 5 --delay-max 10"
