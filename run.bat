@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Folder .venv belum ditemukan.
    echo Jalankan setup.bat terlebih dahulu untuk instalasi awal.
    pause
    exit /b 1
)

echo ==========================================
echo   PR.Social Automation Bot Launcher
echo ==========================================
echo Pilih sumber browser:
echo   1. Chrome Utama (pakai profil ^& login Chrome utama, tanpa start_chrome.bat) [default]
echo   2. Chrome Khusus Bot (harus buka start_chrome.bat port 9222)
set /p "BRW_CHOICE=Masukkan pilihan [1-2, Enter=1]: "

set "BRW_FLAG=--use-main-chrome"
if "%BRW_CHOICE%"=="2" set "BRW_FLAG="

echo.
echo Pilih jaringan tugas:
echo   1. Semua (Prioritas OK.ru, lalu MAX, Instagram ^& TikTok) [default]
echo   2. MAX saja (web.max.ru - buka saluran, Join ^& upload/paste SS)
echo   3. OK.ru saja (Follow/Join ^& Like)
echo   4. Instagram saja (Follow)
echo   5. TikTok saja (Follow)
set /p "NET_CHOICE=Masukkan pilihan [1-5, Enter=1]: "

set "NETWORK=all"
if "%NET_CHOICE%"=="2" set "NETWORK=max"
if "%NET_CHOICE%"=="3" set "NETWORK=ok"
if "%NET_CHOICE%"=="4" set "NETWORK=instagram"
if "%NET_CHOICE%"=="5" set "NETWORK=tiktok"

echo.
echo Pilih mode kecepatan:
echo   1. fast  (cepat ^& stabil) [default]
echo   2. turbo (kecepatan maksimal)
set /p "SPD_CHOICE=Masukkan pilihan [1-2, Enter=1]: "

set "SPEED=fast"
if "%SPD_CHOICE%"=="2" set "SPEED=turbo"

echo.
echo Menjalankan bot: %BRW_FLAG% --network %NETWORK% --speed %SPEED%
echo Tekan Ctrl+C kapan saja untuk berhenti.
echo.
".venv\Scripts\python.exe" bot.py %BRW_FLAG% --network %NETWORK% --speed %SPEED%
echo.
pause
