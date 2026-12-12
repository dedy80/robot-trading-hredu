@echo off
chcp 65001 >nul
cd /d "%~dp0"
call _cari_python.bat
if errorlevel 1 exit /b 1
echo [MODE BINANCE TESTNET - UANG SIMULASI]
echo.
echo Langkah 1: cek koneksi (tanpa memasang order)
%PY% jalankan_binance_testnet.py --cek-koneksi
if errorlevel 1 (
  echo.
  echo Pengecekan gagal. Periksa internet dan file .env, lalu coba lagi.
  pause
  exit /b 1
)
echo.
set /p JALAN=Jalankan robot Testnet sekarang? (y/n): 
if /i not "%JALAN%"=="y" exit /b 0
echo.
echo Robot berjalan. Berhenti: tekan Ctrl+C, atau buat file STOP_ROBOT.txt di folder ini.
%PY% jalankan_binance_testnet.py
pause
