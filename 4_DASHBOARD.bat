@echo off
chcp 65001 >nul
cd /d "%~dp0"
call _cari_python.bat
if errorlevel 1 exit /b 1
echo === DASHBOARD KELAS. Browser akan terbuka otomatis. Tutup jendela ini untuk berhenti ===
%PY% -m streamlit run dashboard.py --browser.gatherUsageStats false
pause
