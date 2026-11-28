@echo off
title Optimus Worker - Matikan Otomatis
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\autostart.ps1" -Disable
pause
