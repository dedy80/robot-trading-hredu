@echo off
chcp 65001 >nul
cd /d "%~dp0"
call _cari_python.bat
if errorlevel 1 exit /b 1
echo === BACKTEST (simulasi pada data harga masa lalu) ===
%PY% jalankan_backtest.py
echo.
echo Grafik PNG dan log transaksi ada di folder "hasil".
pause
