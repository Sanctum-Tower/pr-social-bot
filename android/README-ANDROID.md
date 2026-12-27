# Menjalankan pr-social-bot di HP Android

Fork dari `harlesshann/pr-social-bot`, diadaptasi supaya bisa jalan langsung di
HP tanpa PC. Bot aslinya menyambung ke Chrome lewat Chrome DevTools Protocol
(CDP) di `http://127.0.0.1:9222`; yang ditambah di folder ini adalah jembatan
Android-nya: Termux + Ubuntu (proot-distro) + `adb forward` ke Chrome HP.

> Status: adaptasi ini hasil diskusi desain dan belum teruji di semua HP.
> Jalankan smoke test dan tes 1 tugas dulu sebelum memakai jumlah besar.
> Layar HP harus tetap menyala selama bot jalan; mode layar mati tidak
> dijanjikan bekerja.

## Cara kerjanya

```text
Chrome di HP (sudah login pr.social + Instagram/TikTok/OK.ru/MAX)
        ^  socket chrome_devtools_remote
        |  adb forward tcp:9222  (dari Termux, adb connect ke HP sendiri)
Termux  +  Ubuntu (proot-distro)  ->  python bot.py --cdp http://127.0.0.1:9222
```

Kenapa Ubuntu di dalam Termux? Playwright resmi tidak jalan di Termux native
(platform Android/Bionic tidak didukung). Di dalam Ubuntu (glibc) Playwright
jalan normal, dan karena yang dipakai hanya `connect_over_cdp`, browser
Playwright tidak perlu diunduh — browsernya Chrome HP sendiri, lengkap dengan
sesi login yang sudah ada.

Peran LADB / Shizuku (`rish`, uid=2000 shell): pembantu shell level ADB di HP
sendiri. Script memakainya bila tersedia untuk mencari port Wireless debugging
otomatis, menjaga layar tetap menyala (`svc power stayon`), dan opsional
mematikan pembukaan link ke aplikasi Instagram/TikTok. Tanpa Shizuku pun
jalur manual tetap bisa.

## Syarat

- Android 11+ (Wireless debugging), Termux dari F-Droid (bukan Play Store).
- Google Chrome di HP, sudah login ke pr.social dan akun sosial yang dipakai.
- Ruang kosong sekitar 2 GB untuk Ubuntu + Python + Playwright.
- Wi-Fi menyala (Wireless debugging membutuhkannya, walau connect ke localhost).
- Baterai Termux diset **Tidak dibatasi / Unrestricted**.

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

Memasang `android-tools`, `jq`, `nmap`, `proot-distro`, Ubuntu, lalu Python +
Playwright di Ubuntu (termasuk `libatomic1` yang dibutuhkan driver Playwright
di proot). Lama di unduhan pertama; setelah itu tidak perlu diulang.

## Langkah 3 — Siapkan Chrome HP

1. Login ke `https://pr.social`, Instagram, TikTok, OK.ru, MAX (yang dipakai).
2. `chrome://flags` → cari **DevTools remote debugging** → **Enabled** →
   Relaunch.
3. Aktifkan **Situs desktop / Desktop site** untuk pr.social (menu ⋮ Chrome);
   bot mencari tombol versi desktop. Tampilan mobile bisa membuat selector
   tidak ketemu.
4. Link Instagram/TikTok jangan sampai lompat membuka aplikasi; bot bekerja
   di tab web. Pilihan: matikan "Buka link di aplikasi" manual, atau jalankan
   bot dengan `MANAGE_APP_LINKS=1` (lihat Langkah 6).

Jangan mengubah user-agent tab yang sudah login (mis. lewat
`setUserAgentOverride`); itu bisa memicu pemeriksaan ulang sesi. Emulasi
viewport/user-agent hanya untuk profil tes terpisah, bukan akun asli.

## Langkah 4 — Nyalakan Wireless debugging

Pengaturan → Opsi pengembang → **Wireless debugging** ON. Port connect ada di
baris **IP address & Port** (bukan port pairing 6 digit). Port berubah tiap
Wireless debugging dinyalakan ulang dan setelah HP restart.

`check-cdp.sh` mencari port itu otomatis berlapis: device yang sudah connect
→ port cache terakhir → `rish dumpsys` (Shizuku) → `adb mdns` → `nmap` ke
`127.0.0.1` saja → tanya manual. Pindai jaringan Wi-Fi tidak dilakukan.

Kalau `adb` Termux belum pernah pairing dengan HP ini, pairing dulu sekali:

```bash
# Opsi pengembang > Wireless debugging > Pair device with pairing code
# muncul port pairing + kode 6 digit. Di Termux (split screen membantu):
adb pair 127.0.0.1:<port-pairing>
# masukkan kode 6 digitnya
```

Kode pairing itu rahasia: siapa pun yang memegangnya bisa pairing ke HP kamu.
Jangan dibagikan, jangan di-screenshot ke orang lain.

Opsional, supaya Termux tidak dibunuh Android 12+ (lewat LADB atau `rish`):

```bash
settings put global settings_enable_monitor_phantom_procs false
```

## Langkah 5 — Cek jembatan + smoke test

```bash
bash android/check-cdp.sh
bash android/run-smoke-test.sh
```

Smoke test memeriksa `connect_over_cdp`, `new_page`, screenshot,
`locator.fill`, `keyboard.press`, upload file mode buffer, dan
`Page.bringToFront` di tab tes sementara — tanpa mengerjakan tugas apa pun.
Catatan jujur: upload buffer menghasilkan event `change` dengan
`isTrusted=false`; apakah pr.social menerimanya hanya terbukti saat tes
1 tugas sungguhan. Tab kosong (`url ""`) ditutup otomatis oleh
`check-cdp.sh` karena bisa membuat Playwright menggantung
(`AUTO_CLOSE_EMPTY=0` untuk mematikan).

## Langkah 6 — Jalankan bot (kecil dulu)

```bash
# Preset aman bawaan (Instagram, 5 tugas, jeda 25-65 detik):
bash android/start-phone.sh

# Tes paling kecil, 1 tugas:
bash android/start-phone.sh --network instagram --max-tasks 1 --delay-min 25 --delay-max 65

# Lihat tombol yang terdeteksi tanpa mengerjakan tugas:
bash android/start-phone.sh --inspect

# Sekalian matikan pembukaan link ke aplikasi IG/TikTok selama jalan:
MANAGE_APP_LINKS=1 bash android/start-phone.sh

# Kembalikan pengaturan buka-link kapan pun:
bash android/start-phone.sh --restore-links
```

Semua argumen diteruskan ke `bot.py`. `start-phone.sh` menjaga layar menyala,
mencegah jalan dobel, menulis log ke `~/.cache/pr-social-bot/bot.log`, dan
restart terbatas (bawaan 5 kali, backoff) bila bot/CDP putus. Berhenti dengan
**Ctrl+C**.

Pengaturan buka-link yang dimatikan lewat `MANAGE_APP_LINKS=1` bisa bertahan
setelah HP restart, dan trap pembersih tidak jalan bila proses dibunuh paksa.
Karena itu ada `--restore-links`; jalan manualnya: Pengaturan → Aplikasi →
Instagram/TikTok → Buka secara default → izinkan membuka link.

## Risiko akun (baca sebelum jalan)

- **Tidak ada jeda yang menjamin aman.** Angka preset (25–65 detik, 5 tugas)
  adalah heuristik konservatif, bukan batas resmi Instagram/TikTok/pr.social.
  Mode `fast`/`turbo` bawaan bot sangat agresif; di HP jangan dipakai.
- Akun bisa kena *action block*, "Try Again Later", checkpoint, atau
  pembatasan tugas. Jangan pakai akun utama yang penting.
- Mulai dari 1 tugas, naikkan bertahap sambil mengamati. Berhenti bila muncul
  peringatan/checkpoint; jangan memaksa lanjut.
- Layar harus menyala dan Chrome di foreground. Mengunci layar bisa memutus
  forward CDP di sebagian ROM.

## Keamanan

- **Port 9222 = kendali penuh atas sesi Chrome yang sedang login.** Ia hanya
  di-forward ke `127.0.0.1` HP sendiri. Jangan pernah mengeksposnya ke
  jaringan (tunnel publik, port forwarding router, dsb.).
- Kode pairing Wireless debugging dan port connect jangan dibagikan.
- Jangan commit `.venv-ubuntu/`, `debug_logs/`, profil browser, cookie,
  password, atau API key ke GitHub.

## Troubleshooting

- **`curl 127.0.0.1:9222` gagal** — Chrome terbuka? Flag DevTools remote
  debugging Enabled + Relaunch? Wireless debugging ON? Layar menyala?
  Jalankan ulang `bash android/check-cdp.sh`.
- **`adb connect` gagal** — port berubah setelah restart/Wireless debugging
  dimatikan. Nyalakan lagi; script mencari port baru otomatis, atau masukkan
  manual port di baris "IP address & Port".
- **Tombol Tasks/Start tidak ketemu** — pr.social masih tampilan mobile.
  Aktifkan Desktop site, refresh, tes `--inspect`.
- **Link membuka aplikasi** — pakai `MANAGE_APP_LINKS=1` atau matikan
  pembukaan link manual. Kembalikan dengan `--restore-links`.
- **Termux mati di tengah jalan** — baterai Unrestricted, perintah phantom
  process di atas, dan biarkan wake-lock script bekerja.
- **Screenshot bukti gagal terunggah** — jalur Windows Ctrl+V tidak ada di
  Android. Bot memakai input file/paste sintetis; smoke test menunjukkan
  apakah jalur buffer bekerja dan nilai `isTrusted`-nya.
- **Bot terasa berat / HP RAM kecil** — catat angka RSS dan MemAvailable dari
  smoke test. Patokan diskusi: tetap di proot bila RSS bot ≤250 MB dan
  MemAvailable ≥600 MB; pertimbangkan klien CDP ringan hanya bila RSS
  >350 MB di HP ≤6 GB, MemAvailable <400 MB dengan proses dibunuh (exit 137),
  atau connect sering menggantung >20 detik.

## Melaporkan hasil tes lapangan

Bila membuka issue/laporan, sertakan:

- Model HP, RAM, versi Android, versi Chrome, Termux dari F-Droid atau bukan.
- Kondisi layar/baterai saat tes, dan cara port ditemukan (cache/rish/mdns/
  nmap/manual).
- Keluaran mentah `bash android/run-smoke-test.sh`.
- Apakah upload bukti diterima pr.social, dan apakah link lompat ke aplikasi.
- Berapa tugas selesai dari berapa percobaan (mis. 18/20), dan error persisnya
  bila gagal. Jangan sertakan password, cookie, kode pairing, atau token.
