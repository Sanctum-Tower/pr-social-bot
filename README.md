# PR.Social Follow Automation Bot

Script automation untuk mengerjakan tugas **Follow Instagram** dan **Follow TikTok** di [https://pr.social](https://pr.social) menggunakan **Python**, **Playwright (venv)**, dan **Chrome DevTools Protocol (CDP)**.

## Struktur File

- `bot.py` — Script utama automation.
- `start_chrome.bat` — Membuka Google Chrome dengan mode DevTools (`--remote-debugging-port=9222`) dan profil khusus `chrome_profile`.
- `setup.ps1` — Script otomatis untuk membuat `.venv` dan memasang dependensi.
- `requirements.txt` — Daftar dependensi Python (`playwright>=1.50.0`).
- `debug_logs/` — Menyimpan screenshot otomatis & potongan HTML saat terjadi kendala atau bukti follow.

---

## Prasyarat

1. **Google Chrome** terpasang di Windows.
2. **Python 3.10+** terpasang (disarankan 3.12 / 3.13 jika wheel Playwright belum tersedia di versi Python yang lebih baru).

---

## 1. Instalasi Awal (Cukup Sekali)

Buka **PowerShell**, lalu jalankan:

```powershell
cd "C:\Users\Handy Setiawan\pr_social_bot"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Atau jalankan script setup langsung:

```powershell
cd "C:\Users\Handy Setiawan\pr_social_bot"
.\setup.ps1
```

---

## 2. Persiapan Browser & Login (Cukup Sekali per Akun)

1. Klik dua kali **`start_chrome.bat`** (atau jalankan `.\start_chrome.bat` di PowerShell).
2. Di jendela Chrome yang baru terbuka, login ke semua akun berikut:
   - `https://pr.social`
   - `https://www.instagram.com`
   - `https://www.tiktok.com`
   - `https://ok.ru`
3. Biarkan jendela Chrome tersebut tetap terbuka. Sesi login tersimpan otomatis di folder `chrome_profile`, sehingga lain kali tidak perlu login ulang.

---

## 3. Cara Menjalankan Bot

### Cara A — Langsung lewat Python milik `.venv` (paling praktis)

```powershell
cd "C:\Users\Handy Setiawan\pr_social_bot"

# Jalankan Instagram + TikTok sekaligus (default)
.\.venv\Scripts\python.exe bot.py
```

### Cara B — Aktifkan `.venv` terlebih dahulu

```powershell
cd "C:\Users\Handy Setiawan\pr_social_bot"
.\.venv\Scripts\Activate.ps1
python bot.py
```

Jika berhasil aktif, awal baris PowerShell akan berubah menjadi `(.venv) PS C:\Users\Handy Setiawan\pr_social_bot>`. Untuk keluar dari `.venv`, ketik `deactivate`.

---

## 4. Opsi Perintah (CLI)

| Perintah | Fungsi |
| :--- | :--- |
| `.\.venv\Scripts\python.exe bot.py` | Mode default **`fast`** + prioritas **OK.ru (Follow & Like)**, lalu otomatis lanjut ke **Instagram (Follow)** dan **TikTok (Follow)** jika sudah linked. |
| `.\.venv\Scripts\python.exe bot.py --speed fast` | Mode **`fast`** (cepat & stabil: jeda klik `0.1–0.25 dtk`, jeda antar tugas `1–2 dtk`). |
| `.\.venv\Scripts\python.exe bot.py --speed turbo` | Mode **`turbo`** (kecepatan maksimal: jeda klik `0.03–0.09 dtk`, jeda antar tugas `0.2–0.5 dtk`). |
| `.\.venv\Scripts\python.exe bot.py --network instagram` | Khusus tugas Follow **Instagram** saja. |
| `.\.venv\Scripts\python.exe bot.py --network tiktok` | Khusus tugas Follow **TikTok** saja. |
| `.\.venv\Scripts\python.exe bot.py --network ok` | Khusus tugas **Follow/Join & Like OK.ru** saja. |
| `.\.venv\Scripts\python.exe bot.py --max-tasks 20` | Berhenti otomatis setelah menyelesaikan 20 tugas. |
| `.\.venv\Scripts\python.exe bot.py --delay-min 5 --delay-max 10` | Override jeda acak antar tugas dalam detik (bila tidak diisi, mengikuti `--speed`). |
| `.\.venv\Scripts\python.exe bot.py --cooldown-wait 60` | Mengatur jeda cek ulang saat muncul cooldown `pr.social` (default: `45` detik). |
| `.\.venv\Scripts\python.exe bot.py --keep-tabs` | Tidak menutup tab Instagram/TikTok setelah follow. |
| `.\.venv\Scripts\python.exe bot.py --cdp http://127.0.0.1:9222` | Mengubah alamat endpoint Chrome DevTools. |
| `.\.venv\Scripts\python.exe bot.py --inspect` | Mencetak daftar tombol/link & HTML panel `pr.social` untuk debugging. |

---

## 5. Cara Stop Paksa Bot

1. **Di PowerShell tempat bot berjalan:** tekan **`Ctrl + C`** (bot langsung berhenti).
2. **Jika terminal macet / tidak merespons:** buka PowerShell baru lalu jalankan:
   ```powershell
   taskkill /F /IM python.exe
   ```
3. **Jika ada tugas tersisa di banner hitam `Task in progress` pada website:** klik **`Continue`** -> **`Cancel task`** -> **`Yes, cancel it`**.

---

## 6. Alur Kerja Otomatis Bot

1. Menghubungkan Playwright ke Chrome via DevTools (`http://127.0.0.1:9222`).
2. Membuka `https://pr.social` -> klik **`Tasks`** di sidebar -> menyaring jaringan (`All networks` / `Instagram` / `TikTok`) dan tipe `Follow`.
3. Jika ada tugas menggantung di banner `Task in progress`:
   - Tugas `Follow` -> klik **`Continue`** untuk dilanjutkan.
   - Tugas non-follow (`Like`) -> otomatis dibatalkan (`Cancel` -> `Yes, cancel it`).
4. Klik **`Start · $...`** -> klik icon panah pada kotak **`Open the profile and follow it`**.
5. Di tab Instagram / TikTok yang terbuka -> klik **`Follow`** -> tunggu konfirmasi `Following` -> simpan screenshot bukti otomatis (untuk tugas yang meminta `Add a screenshot`) -> tutup tab.
6. Kembali ke `pr.social` -> klik **`Check my follow`** (atau unggah screenshot bukti + kirim) -> klik **`Next task`**.
7. Berulang otomatis hingga semua tugas selesai atau mencapai `--max-tasks`.

---

## 7. Troubleshooting

- **`Gagal terhubung ke Chrome DevTools (http://127.0.0.1:9222)`**
  Pastikan Chrome sudah dibuka menggunakan `start_chrome.bat`, bukan shortcut Chrome biasa.
- **`Activate.ps1 cannot be loaded because running scripts is disabled`**
  Gunakan Cara A (`.\.venv\Scripts\python.exe bot.py`) tanpa perlu aktivasi `Activate.ps1`.
- **Instagram muncul popup `Try Again Later` (action block)**
  Akun Instagram sedang dibatasi sementara oleh Instagram karena terlalu sering follow. Istirahatkan akun IG beberapa jam, naikkan jeda (`--delay-min 10 --delay-max 20`), atau jalankan khusus TikTok dengan `--network tiktok`.
- **`Your follows are being checked` atau `Hourly limit reached: 50`**
  Batas normal dari `pr.social`. Pada mode default (`--network all`), bot otomatis beralih ke TikTok atau menunggu cooldown selesai tanpa berhenti.
- **`This site can't be reached` / `ERR_NAME_RESOLVED` saat membuka TikTok/Instagram**
  Periksa koneksi internet atau aktifkan *Secure DNS* (`1.1.1.1` Cloudflare / `8.8.8.8` Google) di `Chrome Settings -> Privacy and security -> Security`.
- **Cek penyebab error terakhir**
  Lihat gambar dan file HTML terbaru di folder `debug_logs/`.
