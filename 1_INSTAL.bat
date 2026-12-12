@echo off
chcp 65001 >nul
cd /d "%~dp0"
call _cari_python.bat
if errorlevel 1 exit /b 1
echo === Memasang pustaka yang dibutuhkan (butuh internet, cukup sekali) ===
%PY% -m pip install --upgrade pip
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Instalasi GAGAL. Cek koneksi internet lalu jalankan lagi.
  pause
  exit /b 1
)
echo.
echo Selesai. Sekarang jalankan 2_BACKTEST.bat, 3_PAPER_TRADING.bat atau 4_DASHBOARD.bat
pause
