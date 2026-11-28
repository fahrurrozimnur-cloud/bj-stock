@echo off
title Optimus Worker - Tes Sync
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Jalankan 1-INSTALL.bat dulu. & pause & exit /b 1)
".venv\Scripts\python.exe" -m optimus_worker check
echo.
echo Menjalankan satu kali sync (bisa beberapa menit saat pertama kali karena upload foto)...
".venv\Scripts\python.exe" -m optimus_worker run-once
echo.
echo Selesai. Cek katalog di https://optimus-computindo.vercel.app/katalog
pause
