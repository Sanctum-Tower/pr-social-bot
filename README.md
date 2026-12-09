# PR.Social Automation Bot

Script automation untuk mengerjakan tugas di [https://pr.social](https://pr.social) menggunakan **Python**, **Playwright (`venv`)**, dan **Chrome DevTools Protocol (CDP)**:

- **MAX (`web.max.ru`)** — Buka saluran -> klik **Join** -> screenshot bukti -> unggah / paste `Ctrl+V` -> klik **Send for review/preview** -> **Next task**
- **OK.ru (`ok.ru`)** — Follow/Join & Like (`Class!`) — *prioritas utama di mode default*
- **Instagram** — Follow akun
- **TikTok** — Follow akun (mendukung verifikasi otomatis maupun unggah bukti screenshot otomatis)
- **Browser Utama (`--use-main-chrome`)** — Terhubung langsung ke Chrome/Brave/Edge utama via `chrome://inspect/#remote-debugging` (`DevToolsActivePort`), tanpa perlu `start_chrome.bat`
- **2 Mode Kecepatan** — `--speed fast` (cepat & stabil) dan `--speed turbo` (kecepatan maksimal)

> **Catatan Privasi:** Tidak ada password, cookie, atau token yang disimpan di repositori ini. Sesi login browser tersimpan secara lokal di folder `chrome_profile/` pada perangkat masing-masing pengguna (otomatis diabaikan oleh `.gitignore`).

---

## Struktur File

- `bot.py` — Script utama automation.
- `setup.bat` / `setup.ps1` — Instalasi otomatis `.venv` dan dependensi Python di Windows.
- `start_chrome.bat` / `start_chrome.sh` — Membuka Chrome dengan mode DevTools (`--remote-debugging-port=9222`) dan profil terpisah `chrome_profile/`.
- `run.bat` — Launcher menu interaktif klik 2x untuk Windows.
- `requirements.txt` — Daftar dependensi (`playwright>=1.50.0`).
- `debug_logs/` — Dibuat otomatis saat bot berjalan untuk menyimpan screenshot debug / bukti follow.

---

## Prasyarat

1. **Google Chrome** (atau Chromium di Linux).
2. **Python 3.10+** (disarankan Python **3.12 / 3.13**; pastikan mencentang *"Add Python to PATH"* saat instalasi di Windows).

---

## 1. Unduh Repositori

### Cara 1 — Menggunakan Git
```bash
git clone https://github.com/harlesshann/pr-social-bot.git
cd pr-social-bot
```

### Cara 2 — Tanpa Git (Download ZIP)
1. Buka halaman repositori ini di GitHub.
2. Klik tombol hijau **`<> Code`** -> **`Download ZIP`**.
3. Ekstrak file ZIP ke folder pilihanmu (misal `D:\pr-social-bot`).

---

## 2. Quick Start Windows (Klik 2x Tanpa Terminal)

1. **Instalasi awal (cukup sekali):** klik 2x **`setup.bat`** dan tunggu hingga selesai.
2. **Aktifkan Remote Debugging di Chrome Utama (direkomendasikan):**
   - Buka Chrome utamamu yang sudah login ke `https://pr.social`, `https://web.max.ru`, `https://ok.ru`, `https://www.instagram.com`, dan `https://www.tiktok.com`.
   - Buka tab baru -> ketik **`chrome://inspect/#remote-debugging`** -> centang **`Allow remote debugging for this browser instance`**.
   *(Atau jika ingin profil Chrome terpisah khusus bot, klik 2x `start_chrome.bat`.)*
3. **Jalankan bot:** klik 2x **`run.bat`**, pilih sumber browser (`Chrome Utama`), jaringan (`Semua` / `MAX` / `OK.ru` / `Instagram` / `TikTok`), dan kecepatan (`fast` atau `turbo`). Jika muncul popup konfirmasi di Chrome, klik **Allow**.

---

## 3. Cara Menjalankan via Terminal

### Windows (PowerShell)

```powershell
# 1. Instalasi awal (cukup sekali)
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Buka Chrome mode DevTools, lalu login ke akun-akun yang digunakan
.\start_chrome.bat

# 3. Jalankan bot
.\.venv\Scripts\python.exe bot.py
```

### macOS / Linux

```bash
# 1. Instalasi awal (cukup sekali)
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
chmod +x start_chrome.sh

# 2. Buka Chrome mode DevTools, lalu login ke akun-akun yang digunakan
./start_chrome.sh

# 3. Jalankan bot
./.venv/bin/python bot.py
```

---

## 4. Opsi Perintah (CLI)

| Perintah (Windows) | Fungsi |
| :--- | :--- |
| `.\.venv\Scripts\python.exe bot.py --use-main-chrome` | Hubungkan ke **Chrome utama** (via `DevToolsActivePort`), mode default **`fast`** + prioritas **OK.ru -> MAX -> Instagram -> TikTok**. |
| `.\.venv\Scripts\python.exe bot.py --use-main-chrome --network max` | Khusus tugas **MAX (`web.max.ru`)** di Chrome utama: buka saluran -> Join -> screenshot -> upload/paste `Ctrl+V` -> Send for review/preview -> Next task. |
| `.\.venv\Scripts\python.exe bot.py --use-main-chrome --browser edge` | Gunakan browser utama **Edge** atau **Brave** (`--browser brave`). |
| `.\.venv\Scripts\python.exe bot.py` | Mode Chrome khusus bot (`start_chrome.bat` port 9222), mode default **`fast`**. |
| `.\.venv\Scripts\python.exe bot.py --speed fast` | Mode **`fast`** (cepat & stabil: jeda klik `0.1–0.25 dtk`, jeda antar tugas `1–2 dtk`). |
| `.\.venv\Scripts\python.exe bot.py --speed turbo` | Mode **`turbo`** (kecepatan maksimal: jeda klik `0.03–0.09 dtk`, jeda antar tugas `0.2–0.5 dtk`). |
| `.\.venv\Scripts\python.exe bot.py --network ok` | Khusus tugas **Follow/Join & Like OK.ru** saja. |
| `.\.venv\Scripts\python.exe bot.py --network instagram` | Khusus tugas **Follow Instagram** saja. |
| `.\.venv\Scripts\python.exe bot.py --network tiktok` | Khusus tugas **Follow TikTok** saja. |
| `.\.venv\Scripts\python.exe bot.py --max-tasks 20` | Berhenti otomatis setelah menyelesaikan 20 tugas. |
| `.\.venv\Scripts\python.exe bot.py --delay-min 5 --delay-max 10` | Override jeda acak antar tugas dalam detik (bila tidak diisi, mengikuti `--speed`). |
| `.\.venv\Scripts\python.exe bot.py --cooldown-wait 60` | Mengatur jeda cek ulang saat muncul cooldown `pr.social` (default: `45` detik). |
| `.\.venv\Scripts\python.exe bot.py --keep-tabs` | Tidak menutup tab target setelah aksi selesai. |
| `.\.venv\Scripts\python.exe bot.py --cdp http://127.0.0.1:9222` | Mengubah alamat endpoint Chrome DevTools (atau `--cdp auto` untuk browser utama). |
| `.\.venv\Scripts\python.exe bot.py --inspect` | Mencetak daftar tombol/link & HTML panel `pr.social` untuk debugging. |

*(Di macOS/Linux, ganti `.\.venv\Scripts\python.exe` dengan `./.venv/bin/python`.)*

---

## 5. Cara Stop Paksa Bot

1. **Di jendela terminal/CMD tempat bot berjalan:** tekan **`Ctrl + C`** (bot langsung berhenti).
2. **Jika terminal macet (Windows):** buka PowerShell baru lalu jalankan:
   ```powershell
   taskkill /F /IM python.exe
   ```
3. **Jika ada tugas tersisa di banner `Task in progress` pada website:** klik **`Continue`** -> **`Cancel task`** -> **`Yes, cancel it`**.

---

## 6. Alur Kerja Otomatis Bot

1. Menghubungkan Playwright ke Chrome via DevTools (`http://127.0.0.1:9222`).
2. Membuka `https://pr.social` -> klik **`Tasks`** di sidebar -> mengabaikan jaringan yang masih terkunci (`LINK AN ACCOUNT TO OPEN`).
3. Memprioritaskan jaringan **OK.ru** terlebih dahulu pada mode default (`--network all`), lalu beralih otomatis ke **Instagram** / **TikTok** yang sudah ditautkan saat kosong atau cooldown.
4. Klik **`Start · $...`** -> klik icon panah pada kotak instruksi -> otomatis melakukan **Follow/Join** atau **Like (`Class!`)** pada tab target.
5. Jika halaman target tidak ada (`This page does not exist on OK`), bot otomatis klik **`Link does not work`** -> **`Report the link`** dan langsung melanjutkan ke tugas berikutnya.
6. Kembali ke `pr.social` -> klik **`Check my follow`** / **`Check my like`** (atau mengunggah screenshot bukti otomatis bila diminta) -> klik **`Next task`** dan berulang hingga selesai.

---

## 7. Troubleshooting

- **`Gagal terhubung ke Chrome DevTools (http://127.0.0.1:9222)`**
  Pastikan Chrome dibuka melalui `start_chrome.bat` / `start_chrome.sh`, bukan shortcut Chrome biasa.
- **`Activate.ps1` atau `setup.ps1` diblokir `ExecutionPolicy` di Windows**
  Gunakan **`setup.bat`** dan **`run.bat`** (atau jalankan langsung `.\.venv\Scripts\python.exe bot.py`).
- **Instagram muncul popup `Try Again Later` (action block)**
  Akun Instagram sedang dibatasi sementara oleh Instagram. Istirahatkan akun beberapa jam, atau tambahkan jeda (`--delay-min 8 --delay-max 15`), atau jalankan khusus OK.ru (`--network ok`).
- **`Your follows are being checked` atau `Hourly limit reached: 50`**
  Batas wajar dari `pr.social`. Pada mode default (`--network all`), bot otomatis berpindah ke jaringan lain yang tersedia atau menunggu hingga cooldown selesai.
- **`This site can't be reached` / `ERR_NAME_RESOLVED`**
  Aktifkan *Secure DNS* (Cloudflare `1.1.1.1` atau Google `8.8.8.8`) di `Chrome Settings -> Privacy and security -> Security`.
- **Mengecek penyebab error terakhir**
  Periksa screenshot & file HTML terbaru di folder `debug_logs/`.
