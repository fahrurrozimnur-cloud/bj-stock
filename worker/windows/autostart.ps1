# Optimus Catalog Worker - aktifkan/matikan jalan otomatis saat Windows login.
# Dijalankan lewat 4-AKTIFKAN-OTOMATIS.bat / 5-MATIKAN-OTOMATIS.bat.
param([switch]$Disable)
$ErrorActionPreference = "Stop"
$WorkerDir = Split-Path -Parent $PSScriptRoot
$TaskName = "Optimus Catalog Worker"

if ($Disable) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Worker otomatis dimatikan." -ForegroundColor Yellow
    } else {
        Write-Host "Worker otomatis memang belum aktif."
    }
    exit 0
}

$pythonw = Join-Path $WorkerDir ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) {
    Write-Host "Worker belum terpasang. Jalankan 1-INSTALL.bat dulu." -ForegroundColor Red
    exit 1
}

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "-m optimus_worker loop" -WorkingDirectory $WorkerDir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Sync katalog WhatsApp Optimus ke website setiap beberapa menit" -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Write-Host "Worker otomatis AKTIF: jalan sekarang dan setiap kali Windows login." -ForegroundColor Green
Write-Host "Log: $env:LOCALAPPDATA\OptimusWorker\logs\worker.log (buka lewat LIHAT-LOG.bat)"
Write-Host "Penting: jangan tutup jendela browser WhatsApp milik worker, dan atur laptop agar tidak sleep saat dicolok listrik."
