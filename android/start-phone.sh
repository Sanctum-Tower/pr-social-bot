#!/usr/bin/env bash
# Menjalankan bot.py di HP: bangun jembatan CDP ke Chrome HP, jaga layar
# tetap menyala, lalu jalankan bot di Ubuntu (proot-distro) dengan Playwright.
#
# Tanpa argumen = preset aman bawaan:
#   bash android/start-phone.sh
#     -> --network instagram --max-tasks 5 --delay-min 25 --delay-max 65
# Dengan argumen, semua argumen diteruskan apa adanya ke bot.py:
#   bash android/start-phone.sh --network instagram --max-tasks 1 --delay-min 5 --delay-max 10
#   bash android/start-phone.sh --inspect
#
# Mode khusus:
#   bash android/start-phone.sh --restore-links
#     Mengembalikan pengaturan "buka link di aplikasi" Instagram/TikTok.
#
# Lingkungan opsional:
#   MANAGE_APP_LINKS=1  matikan pembukaan link ke aplikasi IG/TikTok selama
#                       bot jalan (bawaan 0 = tidak mengubah apa pun).
#   MAX_RESTARTS=5      batas restart otomatis bila bot/CDP putus di tengah.
#
# Berhenti dengan Ctrl+C. Layar HP harus tetap menyala selama bot jalan;
# mode layar mati tidak dijanjikan bekerja.
set -uo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

CACHE_DIR="$HOME/.cache/pr-social-bot"
mkdir -p "$CACHE_DIR"
LOG_FILE="$CACHE_DIR/bot.log"
LINKS_MARKER="$CACHE_DIR/app_links_disabled"
MANAGE_APP_LINKS="${MANAGE_APP_LINKS:-0}"
MAX_RESTARTS="${MAX_RESTARTS:-5}"
APP_LINK_PACKAGES="com.instagram.android com.zhiliaoapp.musically com.ss.android.ugc.trill"

set_app_links() {
  # $1 = true (boleh buka di aplikasi) / false (jangan)
  local value="$1" pkg
  command -v rish >/dev/null 2>&1 || return 1
  for pkg in $APP_LINK_PACKAGES; do
    rish -c "pm set-app-links-allowed --package $pkg $value" >/dev/null 2>&1 || true
  done
}

if [ "${1:-}" = "--restore-links" ]; then
  if set_app_links true; then
    rm -f "$LINKS_MARKER"
    echo "Pengaturan buka-link Instagram/TikTok dikembalikan."
    echo "Kalau masih membuka aplikasi, cek manual: Pengaturan > Aplikasi >"
    echo "Instagram/TikTok > Buka secara default > izinkan membuka link."
  else
    echo "rish (Shizuku) tidak ditemukan. Kembalikan manual lewat:" >&2
    echo "Pengaturan > Aplikasi > Instagram/TikTok > Buka secara default." >&2
    exit 1
  fi
  exit 0
fi

# --- preset aman -------------------------------------------------------------
if [ "$#" -eq 0 ]; then
  set -- --network instagram --max-tasks 5 --delay-min 25 --delay-max 65
  echo "Preset aman bawaan dipakai: $*"
  echo "(Beri argumen sendiri untuk mengubahnya. Jeda ini bukan jaminan"
  echo " bebas action block; lihat README-ANDROID.md bagian Risiko akun.)"
fi

# Peringatan bila jeda yang diminta terlalu agresif untuk HP/akun.
prev=""
for arg in "$@"; do
  if [ "$prev" = "--delay-min" ]; then
    case "$arg" in
      ''|*[!0-9]*) ;;
      *) if [ "$arg" -lt 10 ]; then
           echo "Peringatan: --delay-min $arg sangat cepat; risiko action block naik." >&2
         fi ;;
    esac
  fi
  prev="$arg"
done

if [ ! -x "$REPO_DIR/.venv-ubuntu/bin/python" ]; then
  echo "Playwright belum terpasang. Jalankan dulu: bash android/setup-termux.sh" >&2
  exit 1
fi

# --- kunci supaya tidak jalan dobel ------------------------------------------
LOCK_DIR="$CACHE_DIR/start-phone.lockdir"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  echo "Bot sepertinya sudah jalan (kunci $LOCK_DIR ada)." >&2
  echo "Kalau yakin tidak ada yang jalan, hapus kunci itu lalu coba lagi." >&2
  exit 1
fi

cleanup() {
  if command -v rish >/dev/null 2>&1; then
    rish -c 'svc power stayon false' >/dev/null 2>&1 || true
  fi
  termux-wake-unlock >/dev/null 2>&1 || true
  rmdir "$LOCK_DIR" 2>/dev/null || true
}
trap cleanup EXIT
trap 'echo; echo "Dihentikan (Ctrl+C)."; exit 130' INT TERM

# --- jaga HP tetap bangun ------------------------------------------------------
termux-wake-lock >/dev/null 2>&1 || true
if command -v rish >/dev/null 2>&1; then
  # Layar tetap menyala selama bot jalan (dikembalikan di cleanup).
  rish -c 'svc power stayon true' >/dev/null 2>&1 || true
fi

if [ "$MANAGE_APP_LINKS" = "1" ]; then
  if set_app_links false; then
    : >"$LINKS_MARKER"
    echo "Pembukaan link ke aplikasi IG/TikTok dimatikan sementara."
    echo "Kembalikan kapan pun dengan: bash android/start-phone.sh --restore-links"
    echo "(Pengaturan ini bisa bertahan setelah HP restart; trap tidak jalan"
    echo " bila proses dibunuh paksa, jadi marker + --restore-links disiapkan.)"
  else
    echo "MANAGE_APP_LINKS=1 tapi rish tidak ada; pengaturan link tidak diubah." >&2
  fi
fi

# --- jalankan dengan restart terbatas -----------------------------------------
attempt=0
backoff=5
while :; do
  attempt=$((attempt + 1))
  if ! bash "$REPO_DIR/android/check-cdp.sh"; then
    echo "Jembatan CDP belum beres." >&2
    if [ "$attempt" -gt "$MAX_RESTARTS" ]; then
      echo "Sudah $MAX_RESTARTS kali mencoba, berhenti." >&2
      exit 1
    fi
    echo "Coba lagi dalam ${backoff} detik (percobaan $attempt/$MAX_RESTARTS)..."
    sleep "$backoff"
    backoff=$((backoff < 60 ? backoff * 2 : 60))
    continue
  fi

  echo "==> Menjalankan bot di Ubuntu (proot) -> Chrome HP via CDP 127.0.0.1:9222"
  echo "    Argumen bot.py: $*"
  echo "    Log: $LOG_FILE   Berhenti: Ctrl+C"
  set +e
  proot-distro login --bind "$REPO_DIR:/root/pr-social-bot" ubuntu -- \
    bash -lc 'cd /root/pr-social-bot && exec .venv-ubuntu/bin/python bot.py --cdp http://127.0.0.1:9222 "$@"' \
    bash "$@" 2>&1 | tee -a "$LOG_FILE"
  status=${PIPESTATUS[0]}

  if [ "$status" -eq 0 ]; then
    echo "Bot selesai normal."
    exit 0
  fi
  if [ "$status" -eq 130 ]; then
    exit 130
  fi
  echo "Bot berhenti dengan status $status." >&2
  if [ "$attempt" -gt "$MAX_RESTARTS" ]; then
    echo "Sudah $MAX_RESTARTS kali restart, berhenti. Lihat log: $LOG_FILE" >&2
    exit "$status"
  fi
  echo "Restart dalam ${backoff} detik (percobaan $attempt/$MAX_RESTARTS)..."
  sleep "$backoff"
  backoff=$((backoff < 60 ? backoff * 2 : 60))
done
