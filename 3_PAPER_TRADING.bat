@echo off
chcp 65001 >nul
cd /d "%~dp0"
call _cari_python.bat
if errorlevel 1 exit /b 1
echo === PAPER TRADING (harga live Indodax, saldo simulasi). Tekan Ctrl+C untuk berhenti ===
%PY% jalankan_paper.py
pause
