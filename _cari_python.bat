@echo off
rem Mencari perintah Python di Windows (py atau python). Dipakai oleh file .bat lain.
set PY=
py -3 --version >nul 2>&1 && set PY=py -3
if "%PY%"=="" (python --version >nul 2>&1 && set PY=python)
if "%PY%"=="" (
  echo.
  echo Python belum terpasang. Unduh dari https://www.python.org/downloads/
  echo Saat instal, CENTANG "Add python.exe to PATH". Lalu jalankan file ini lagi.
  echo.
  pause
  exit /b 1
)
