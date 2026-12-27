#!/usr/bin/env bash
# Membangun jembatan adb -> Chrome HP dan mengetes endpoint CDP 127.0.0.1:9222.
# Aman dijalankan berulang kali; start-phone.sh juga memanggil script ini.
#
# Pencarian port Wireless debugging berlapis, dari yang paling ringan:
#   1. device adb yang sudah connect
#   2. port terakhir yang berhasil (cache)
#   3. rish (Shizuku) dumpsys adb / mdns
#   4. adb mdns services
#   5. nmap ke 127.0.0.1 saja (jalan terakhir; matikan dengan NMAP_SCAN=0)
#   6. tanya manual (hanya bila terminal interaktif)
#
# Tab kosong (url "") ditutup otomatis karena tab seperti itu bisa membuat
# Playwright connect_over_cdp menggantung. Matikan dengan AUTO_CLOSE_EMPTY=0.
set -uo pipefail

CDP_PORT="${CDP_PORT:-9222}"
AUTO_CLOSE_EMPTY="${AUTO_CLOSE_EMPTY:-1}"
NMAP_SCAN="${NMAP_SCAN:-1}"
CACHE_DIR="$HOME/.cache/pr-social-bot"
CACHE_FILE="$CACHE_DIR/last_adb_port"
mkdir -p "$CACHE_DIR"

log() { printf '[check-cdp] %s\n' "$*" >&2; }

cdp_ok() {
  curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version" >/dev/null 2>&1
}

close_empty_tabs() {
  [ "$AUTO_CLOSE_EMPTY" = "1" ] || return 0
  command -v jq >/dev/null 2>&1 || return 0
  local ids id
  ids="$(curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/list" 2>/dev/null \
    | jq -r '.[] | select(.type=="page" and (.url=="" or .url=="about:blank#blocked")) | .id' 2>/dev/null || true)"
  for id in $ids; do
    log "Menutup tab kosong ($id) supaya Playwright tidak menggantung."
    curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/close/$id" >/dev/null 2>&1 || true
  done
}

show_tabs() {
  if command -v jq >/dev/null 2>&1; then
    curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/list" 2>/dev/null \
      | jq -r '.[] | select(.type=="page") | "  - \(.title)  <\(.url)>"' 2>/dev/null || true
  fi
}

adb_device_ready() {
  adb devices 2>/dev/null | awk '$2=="device"{found=1} END{exit !found}'
}

try_connect() {
  local port="$1"
  [ -n "$port" ] || return 1
  case "$port" in *[!0-9]*) return 1 ;; esac
  adb connect "127.0.0.1:$port" >/dev/null 2>&1 || true
  if adb_device_ready; then
    printf '%s\n' "$port" >"$CACHE_FILE"
    log "adb connect ke 127.0.0.1:$port berhasil."
    return 0
  fi
  return 1
}

find_and_connect() {
  # 1. Sudah connect?
  if adb_device_ready; then
    log "adb sudah connect."
    return 0
  fi

  # 2. Port cache terakhir.
  if [ -f "$CACHE_FILE" ]; then
    local cached
    cached="$(tr -dc '0-9' <"$CACHE_FILE")"
    if [ -n "$cached" ] && try_connect "$cached"; then
      return 0
    fi
  fi

  # 3. Shizuku rish: tanya langsung ke sistem port Wireless debugging-nya.
  if command -v rish >/dev/null 2>&1; then
    local dump port
    dump="$(rish -c 'dumpsys adb' 2>/dev/null || true)"
    port="$(printf '%s\n' "$dump" | grep -oiE '(tls_port|wifi_port|port)[^0-9]{0,12}([0-9]{4,5})' \
      | grep -oE '[0-9]{4,5}' | tail -n 1 || true)"
    if [ -n "${port:-}" ] && try_connect "$port"; then
      return 0
    fi
    dump="$(rish -c 'dumpsys mdns' 2>/dev/null || true)"
    port="$(printf '%s\n' "$dump" | grep -i 'adb-tls-connect' \
      | grep -oE ':[0-9]{4,5}' | tr -dc '0-9\n' | head -n 1 || true)"
    if [ -n "${port:-}" ] && try_connect "$port"; then
      return 0
    fi
  fi

  # 4. adb mdns (tidak semua build adb Termux mendukungnya).
  local mdns_port
  mdns_port="$(adb mdns services 2>/dev/null | grep -i 'adb-tls-connect' \
    | grep -oE ':[0-9]{4,5}' | tr -dc '0-9\n' | head -n 1 || true)"
  if [ -n "${mdns_port:-}" ] && try_connect "$mdns_port"; then
    return 0
  fi

  # 5. nmap localhost saja. Port Wireless debugging biasanya di kisaran
  #    30000-49999. Ini hanya memindai HP sendiri, bukan jaringan Wi-Fi.
  if [ "$NMAP_SCAN" = "1" ] && command -v nmap >/dev/null 2>&1; then
    log "Mencari port Wireless debugging di 127.0.0.1 dengan nmap (jalan terakhir)..."
    local candidates p
    candidates="$(nmap -Pn -T4 --max-retries 1 -p 30000-49999 --open 127.0.0.1 2>/dev/null \
      | awk -F/ '/^[0-9]+\/tcp/{print $1}' || true)"
    for p in $candidates; do
      if try_connect "$p"; then
        return 0
      fi
    done
  fi

  # 6. Tanya manual.
  if [ -t 0 ]; then
    echo "adb belum connect ke HP ini."
    echo "Buka Pengaturan > Opsi pengembang > Wireless debugging,"
    echo "lihat baris 'IP address & Port', lalu masukkan angka port-nya."
    echo "(Bukan port pairing 6 digit. Kalau belum pernah pairing, lihat README-ANDROID.md.)"
    local manual
    read -r -p "Port Wireless debugging: " manual || manual=""
    if [ -n "${manual:-}" ] && try_connect "$manual"; then
      return 0
    fi
  fi

  return 1
}

# --- main -------------------------------------------------------------------

if cdp_ok; then
  close_empty_tabs
  echo "CDP sudah jalan di http://127.0.0.1:${CDP_PORT}"
  curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version"
  echo
  echo "Tab yang terbuka:"
  show_tabs
  exit 0
fi

if ! command -v adb >/dev/null 2>&1; then
  echo "adb belum ada. Jalankan dulu: bash android/setup-termux.sh" >&2
  exit 1
fi

if ! find_and_connect; then
  cat >&2 <<'EOF'
adb belum bisa connect ke HP ini. Periksa:
  1. Wireless debugging ON (Pengaturan > Opsi pengembang). Ia mati sendiri
     setelah HP restart dan port-nya berganti.
  2. Sudah pernah pairing? Kalau belum, pairing sekali dengan kode 6 digit
     (lihat README-ANDROID.md). Kode pairing itu rahasia, jangan dibagikan.
  3. Wi-Fi menyala (Wireless debugging membutuhkannya).
Lalu jalankan lagi: bash android/check-cdp.sh
EOF
  exit 1
fi

log "Forward tcp:${CDP_PORT} -> socket DevTools Chrome HP..."
adb forward --remove "tcp:${CDP_PORT}" >/dev/null 2>&1 || true
if ! adb forward "tcp:${CDP_PORT}" localabstract:chrome_devtools_remote; then
  echo "adb forward gagal. Pastikan Chrome terbuka dan flag DevTools remote" >&2
  echo "debugging Enabled (chrome://flags), lalu coba lagi." >&2
  exit 1
fi

for _ in 1 2 3 4 5 6 7 8 9 10; do
  if cdp_ok; then
    close_empty_tabs
    echo "Berhasil. Endpoint CDP Chrome HP:"
    curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version"
    echo
    echo "Tab yang terbuka:"
    show_tabs
    exit 0
  fi
  sleep 1
done

cat >&2 <<'EOF'
CDP belum menjawab. Periksa berurutan:
  1. Chrome di HP sedang terbuka (bukan tertutup dari recent apps),
     dan layar menyala.
  2. chrome://flags > cari "DevTools remote debugging" > Enabled > Relaunch.
  3. Wireless debugging masih ON.
  4. adb devices menunjukkan satu device berstatus "device",
     bukan "unauthorized" / "offline". Kalau unauthorized, pairing ulang.
Lalu jalankan lagi: bash android/check-cdp.sh
EOF
exit 1
