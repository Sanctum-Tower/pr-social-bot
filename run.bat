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
echo Pilih jaringan tugas:
echo   1. Semua (Prioritas OK.ru, lalu Instagram ^& TikTok) [default]
echo   2. OK.ru saja (Follow/Join ^& Like)
echo   3. Instagram saja (Follow)
echo   4. TikTok saja (Follow)
set /p "NET_CHOICE=Masukkan pilihan [1-4, Enter=1]: "

set "NETWORK=all"
if "%NET_CHOICE%"=="2" set "NETWORK=ok"
if "%NET_CHOICE%"=="3" set "NETWORK=instagram"
if "%NET_CHOICE%"=="4" set "NETWORK=tiktok"

echo.
echo Pilih mode kecepatan:
echo   1. fast  (cepat ^& stabil) [default]
echo   2. turbo (kecepatan maksimal)
set /p "SPD_CHOICE=Masukkan pilihan [1-2, Enter=1]: "

set "SPEED=fast"
if "%SPD_CHOICE%"=="2" set "SPEED=turbo"

echo.
echo Menjalankan bot: --network %NETWORK% --speed %SPEED%
echo Tekan Ctrl+C kapan saja untuk berhenti.
echo.
".venv\Scripts\python.exe" bot.py --network %NETWORK% --speed %SPEED%
echo.
pause
