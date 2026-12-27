# Menjalankan pr-social-bot di HP Android

Fork dari `harlesshann/pr-social-bot`, diadaptasi supaya bisa jalan langsung di HP
tanpa PC. Bot aslinya tidak diubah: ia memang sudah menyambung ke Chrome lewat
Chrome DevTools Protocol (CDP) di `http://127.0.0.1:9222`. Yang ditambah di sini
hanyalah jembatan Android-nya.

## Cara kerjanya

```text
Chrome di HP (sudah login pr.social + Instagram/TikTok/OK.ru/MAX)
        ^  socket chrome_devtools_remote
        |  adb forward tcp:9222  (dijalankan dari Termux, adb connect ke HP sendiri)
Termux  +  Ubuntu (proot-distro)  ->  python bot.py --cdp http://127.0.0.1:9222
```

Kenapa Ubuntu di dalam Termux? Playwright resmi tidak jalan di Termux native
(platform Android/Bionic tidak didukung). Di dalam Ubuntu (glibc) Playwright
jalan normal, dan karena yang dipakai hanya `connect_over_cdp`, tidak perlu
mengunduh browser Playwright sama sekali — browsernya adalah Chrome HP kamu
sendiri, lengkap dengan sesi login yang sudah ada.

Peran LADB / Shizuku: keduanya memberi shell level ADB di HP sendiri. Itu
berguna untuk menyalakan Wireless debugging dan melonggarkan batas proses
latar belakang Android 12+ (phantom process) supaya Termux tidak dibunuh di
tengah jalan. Script di sini memakai `adb` dari Termux (`android-tools`)
yang connect ke HP sendiri lewat Wireless debugging; LADB/Shizuku sifatnya
pembantu, bukan pengganti Termux.

## Syarat

- Android 11+ (Wireless debugging), Termux dari F-Droid (bukan Play Store).
- Google Chrome di HP, sudah login ke pr.social dan akun sosial yang dipakai.
- Ruang kosong sekitar 2 GB untuk Ubuntu + Python + Playwright.
- Wi-Fi menyala (Wireless debugging butuh itu, walau connect-nya ke localhost).

## Langkah 1 — Clone fork ini di Termux

```bash
pkg update -y && pkg install -y git
git clone https://github.com/Sanctum-Tower/pr-social-bot.git
cd pr-social-bot
```

## Langkah 2 — Install sekali saja

```bash
bash android/setup-termux.sh
```

Script ini memasang `android-tools`, `proot-distro`, Ubuntu, lalu Python +
Playwright di dalam Ubuntu. Lama di unduhan pertama; setelah itu tidak perlu
diulang.

## Langkah 3 — Siapkan Chrome HP

1. Buka Chrome, login ke `https://pr.social`, Instagram, TikTok, OK.ru, MAX
   (yang mau dipakai saja).
2. Buka `chrome://flags`, cari **DevTools remote debugging**, set **Enabled**,
   lalu Relaunch. (Di Chrome lama opsi ini kadang sudah aktif bawaan.)
3. Aktifkan **Situs desktop / Desktop site** untuk pr.social (menu ⋮ Chrome),
   karena bot mencari tombol versi desktop (sidebar Tasks, panel kanan).
   Kalau tampilannya mobile, selector bisa tidak ketemu.
4. Supaya link Instagram/TikTok tidak lompat membuka aplikasi, matikan
   "Buka link di aplikasi" untuk Chrome bila ada, atau set Chrome sebagai
   pembuka link default. Bot bekerja di tab web, bukan di aplikasi.

## Langkah 4 — Nyalakan Wireless debugging

Pengaturan → Opsi pengembang → **Wireless debugging** ON.
Catat angka port pada baris **IP address & Port** (port connect, bukan port
pairing 6 digit). Port ini berubah tiap Wireless debugging dimatikan/dinyalakan
lagi dan setelah HP restart.

Kalau `adb` di Termux belum pernah pairing dengan HP ini, pairing dulu sekali:

```bash
# Di Opsi pengembang > Wireless debugging > Pair device with pairing code
# akan muncul port pairing + kode 6 digit. Di Termux (split screen membantu):
adb pair 127.0.0.1:<port-pairing>
# masukkan kode 6 digitnya
```

Shizuku yang sudah jalan juga bisa dipakai untuk memeriksa shell:
`rish -c 'id'` harus menunjukkan `uid=2000(shell)`.

Opsional, supaya Termux tidak dibunuh Android 12+ saat layar mati
(jalankan lewat LADB, atau `rish -c '...'` dari Termux):

```bash
settings put global settings_enable_monitor_phantom_procs false
```

Dan di pengaturan baterai HP, set Termux ke **Tidak dibatasi / Unrestricted**.

## Langkah 5 — Cek jembatan CDP

```bash
bash android/check-cdp.sh
```

Script akan meminta port Wireless debugging bila `adb` belum connect, lalu
mem-forward `tcp:9222` ke socket Chrome dan mengetes
`http://127.0.0.1:9222/json/version`. Kalau JSON-nya keluar, jembatannya beres.

## Langkah 6 — Jalankan bot (tes kecil dulu)

```bash
# Tes 1 tugas, jeda santai:
bash android/start-phone.sh --network instagram --max-tasks 1 --delay-min 5 --delay-max 10

# Lihat tombol yang terdeteksi tanpa mengerjakan tugas:
bash android/start-phone.sh --inspect

# Jalan normal semua jaringan:
bash android/start-phone.sh --network all --delay-min 5 --delay-max 10
```

Semua argumen setelah `start-phone.sh` diteruskan apa adanya ke `bot.py`
(`--network`, `--max-tasks`, `--speed`, `--delay-min/max`, `--keep-tabs`,
`--inspect`). Berhenti dengan **Ctrl+C** di Termux.

Catatan kecepatan: mode `fast`/`turbo` bawaan bot sangat agresif untuk HP dan
untuk akun Instagram/TikTok (gampang kena *action block* / "Try Again Later").
Di HP pakai `--delay-min 5 --delay-max 10` seperti contoh, dan jangan pakai
akun utama yang penting.

## Troubleshooting

- **`curl 127.0.0.1:9222` gagal / kosong** — Chrome belum membuka socket
  DevTools. Pastikan Chrome sedang terbuka, flag DevTools remote debugging
  Enabled + Relaunch, Wireless debugging ON, lalu ulangi `check-cdp.sh`.
  Forward bisa putus setelah layar terkunci di sebagian ROM; jalankan ulang
  `check-cdp.sh`.
- **`adb connect` gagal** — port salah. Pakai port pada baris
  "IP address & Port", bukan port pairing. Setelah HP restart, Wireless
  debugging mati sendiri dan portnya ganti; nyalakan lagi dan catat port baru.
- **Bot tidak menemukan tombol Tasks / Start** — tampilan pr.social masih
  mobile. Aktifkan Desktop site untuk pr.social, refresh, lalu tes
  `--inspect` untuk melihat tombol yang terbaca.
- **Link target membuka aplikasi Instagram/TikTok** — bot hanya bisa bekerja
  di tab Chrome. Matikan pembukaan link ke aplikasi untuk domain tersebut.
- **Termux mati di tengah jalan** — set baterai Termux ke Unrestricted,
  jalankan perintah phantom process di atas lewat LADB/Shizuku, dan biarkan
  `termux-wake-lock` aktif (script start sudah menyalakannya).
- **Screenshot bukti gagal terunggah** — jalur Windows Ctrl+V memang tidak ada
  di Android; bot memakai input file dan paste sintetis lewat JavaScript,
  yang tetap jalan di Chrome HP.

## Keamanan

- Port 9222 hanya di-forward ke `127.0.0.1` HP sendiri. Siapa pun yang bisa
  mengakses port itu bisa mengendalikan Chrome yang sedang login, jadi jangan
  pernah mengeksposnya ke jaringan (mis. lewat tunnel publik).
- Jangan commit folder `.venv-ubuntu/`, `debug_logs/`, atau profil browser
  apa pun ke GitHub.
- Jangan berikan password, cookie, atau API key ke siapa pun.
