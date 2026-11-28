@echo off
title Optimus Worker - Aktifkan Otomatis
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\autostart.ps1"
pause
