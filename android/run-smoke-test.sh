#!/usr/bin/env bash
# Menjalankan android/smoke_test.py di Ubuntu proot: tes jembatan CDP ke
# Chrome HP tanpa mengerjakan tugas apa pun.
#   bash android/run-smoke-test.sh
set -uo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

if [ ! -x "$REPO_DIR/.venv-ubuntu/bin/python" ]; then
  echo "Playwright belum terpasang. Jalankan dulu: bash android/setup-termux.sh" >&2
  exit 1
fi

if ! bash "$REPO_DIR/android/check-cdp.sh"; then
  echo "Jembatan CDP belum beres, smoke test tidak dijalankan." >&2
  exit 1
fi

exec proot-distro login --bind "$REPO_DIR:/root/pr-social-bot" ubuntu -- \
  bash -lc 'cd /root/pr-social-bot && exec .venv-ubuntu/bin/python android/smoke_test.py'
