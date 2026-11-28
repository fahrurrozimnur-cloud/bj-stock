@echo off
set LOG=%LOCALAPPDATA%\OptimusWorker\logs\worker.log
if exist "%LOG%" (start "" notepad "%LOG%") else (echo Belum ada log di %LOG% & pause)
