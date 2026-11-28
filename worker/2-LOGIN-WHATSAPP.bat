@echo off
title Optimus Worker - Login WhatsApp
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Jalankan 1-INSTALL.bat dulu. & pause & exit /b 1)
".venv\Scripts\python.exe" -m optimus_worker login
pause
