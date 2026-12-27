#!/usr/bin/env bash
# Membangun jembatan adb -> Chrome HP dan mengetes endpoint CDP 127.0.0.1:9222.
# Aman dijalankan berulang kali; start-phone.sh juga memanggil logika yang sama.
set -uo pipefail

CDP_PORT="${CDP_PORT:-9222}"

cdp_ok() {
  curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version" >/dev/null 2>&1
}

if cdp_ok; then
  echo "CDP sudah jalan di http://127.0.0.1:${CDP_PORT}"
  curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version"
  echo
  exit 0
fi

if ! command -v adb >/dev/null 2>&1; then
  echo "adb belum ada. Jalankan dulu: bash android/setup-termux.sh" >&2
  exit 1
fi

# adb di Termux connect ke HP sendiri lewat Wireless debugging.
if ! adb devices 2>/dev/null | grep -qw device; then
  echo "adb belum connect ke HP ini."
  echo "Buka Pengaturan > Opsi pengembang > Wireless debugging,"
  echo "lihat baris 'IP address & Port', lalu masukkan angka port-nya."
  echo "(Bukan port pairing 6 digit. Kalau belum pernah pairing, lihat README-ANDROID.md.)"
  read -r -p "Port Wireless debugging: " WD_PORT
  if [ -z "${WD_PORT}" ]; then
    echo "Port kosong, berhenti." >&2
    exit 1
  fi
  adb connect "127.0.0.1:${WD_PORT}" || true
fi

echo "==> Forward tcp:${CDP_PORT} -> socket DevTools Chrome HP..."
adb forward --remove "tcp:${CDP_PORT}" >/dev/null 2>&1 || true
adb forward "tcp:${CDP_PORT}" localabstract:chrome_devtools_remote

for _ in 1 2 3 4 5 6 7 8 9 10; do
  if cdp_ok; then
    echo "Berhasil. Endpoint CDP Chrome HP:"
    curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/version"
    echo
    echo "Tab yang terbuka:"
    curl -fsS --max-time 3 "http://127.0.0.1:${CDP_PORT}/json/list" | head -c 2000
    echo
    exit 0
  fi
  sleep 1
done

cat >&2 <<'EOF'
CDP belum menjawab. Periksa berurutan:
  1. Chrome di HP sedang terbuka (bukan tertutup dari recent apps).
  2. chrome://flags > cari "DevTools remote debugging" > Enabled > Relaunch.
  3. Wireless debugging masih ON (mati sendiri setelah HP restart,
     dan port-nya berganti).
  4. adb devices menunjukkan satu device berstatus "device",
     bukan "unauthorized" / "offline". Kalau unauthorized, pairing ulang.
Lalu jalankan lagi: bash android/check-cdp.sh
EOF
exit 1
