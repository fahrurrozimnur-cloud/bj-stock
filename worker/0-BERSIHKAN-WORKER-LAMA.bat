@echo off
title Optimus Worker - Bersihkan Worker Lama
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\bersihkan-lama.ps1"
pause
