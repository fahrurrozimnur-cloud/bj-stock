# Optimus Catalog Worker - bersihkan worker lama sebelum setup ulang.
# Dijalankan lewat 0-BERSIHKAN-WORKER-LAMA.bat dari folder worker BARU:
#   1) matikan worker otomatis + proses worker lama yang masih jalan,
#   2) cari folder worker lama, salin .env (secret key) ke folder baru,
#   3) hapus folder worker lama (tanya dulu satu per satu).
# Login WhatsApp dan riwayat sync di %LOCALAPPDATA%\OptimusWorker TIDAK disentuh.
param([string[]]$SearchRoots)
$ErrorActionPreference = "Stop"
$WorkerDir = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).Path.TrimEnd('\', '/')
$TaskName = "Optimus Catalog Worker"
Write-Host ""
Write-Host "=== Optimus Catalog Worker: bersihkan worker lama ===" -ForegroundColor Magenta
Write-Host "Folder worker BARU: $WorkerDir"

function Get-WorkerRoot([string]$Path) {
    # Folder worker = folder yang berisi optimus_worker\__main__.py
    if (-not $Path) { return $null }
    try {
        $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\', '/')
    } catch { return $null }
    if (Test-Path -LiteralPath (Join-Path (Join-Path $full "optimus_worker") "__main__.py")) { return $full }
    return $null
}

function Test-SameOrInside([string]$Child, [string]$Parent) {
    $c = $Child.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    $p = $Parent.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    return $c.StartsWith($p, [System.StringComparison]::OrdinalIgnoreCase)
}

$candidates = New-Object System.Collections.Generic.List[string]
$activeDir = $null

# 1a) Worker otomatis (Task Scheduler). Semua versi worker memakai nama tugas yang sama.
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task) {
    $action = $task.Actions | Select-Object -First 1
    $activeDir = Get-WorkerRoot $action.WorkingDirectory
    if (-not $activeDir -and $action.Execute) {
        # ...\<folder worker>\.venv\Scripts\pythonw.exe
        $activeDir = Get-WorkerRoot (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $action.Execute)))
    }
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    if ($activeDir) {
        Write-Host "Worker otomatis yang selama ini jalan: $activeDir" -ForegroundColor Yellow
        $candidates.Add($activeDir)
    }
    Write-Host "Worker otomatis dimatikan."
} else {
    Write-Host "Tidak ada worker otomatis yang aktif."
}

# 1b) Proses worker yang masih jalan (termasuk yang dibuka manual di jendela hitam).
$procs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -match 'optimus_worker' })
foreach ($proc in $procs) {
    if ($proc.ExecutablePath) {
        $dir = Get-WorkerRoot (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $proc.ExecutablePath)))
        if ($dir) { $candidates.Add($dir) }
    }
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
}
if ($procs.Count -gt 0) {
    Write-Host "$($procs.Count) proses worker lama dihentikan."
    Start-Sleep -Seconds 2
}

# 2) Cari folder worker lama di folder user dan drive lain.
Write-Host "Mencari folder worker lama (bisa 1-2 menit)..."
$searches = @()
if ($SearchRoots) {
    foreach ($root in $SearchRoots) { $searches += @{ Path = $root; Depth = 6 } }
} else {
    $skipProfile = @("AppData", "Application Data", "Local Settings")
    if ($env:USERPROFILE -and (Test-Path -LiteralPath $env:USERPROFILE)) {
        Get-ChildItem -LiteralPath $env:USERPROFILE -Directory -Force -ErrorAction SilentlyContinue |
            Where-Object { $skipProfile -notcontains $_.Name } |
            ForEach-Object { $searches += @{ Path = $_.FullName; Depth = 5 } }
    }
    $skipRoot = @("Windows", "Program Files", "Program Files (x86)", "ProgramData", "Users", '$Recycle.Bin',
        "System Volume Information", "Recovery", "PerfLogs")
    Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue |
        Where-Object { $_.Root -and (Test-Path -LiteralPath $_.Root) } |
        ForEach-Object {
            Get-ChildItem -LiteralPath $_.Root -Directory -Force -ErrorAction SilentlyContinue |
                Where-Object { $skipRoot -notcontains $_.Name } |
                ForEach-Object { $searches += @{ Path = $_.FullName; Depth = 3 } }
        }
}
foreach ($search in $searches) {
    Get-ChildItem -LiteralPath $search.Path -Filter "__main__.py" -File -Recurse -Depth $search.Depth -Force `
        -ErrorAction SilentlyContinue |
        Where-Object { $_.Directory.Name -eq "optimus_worker" } |
        ForEach-Object {
            $dir = Get-WorkerRoot $_.Directory.Parent.FullName
            if ($dir) { $candidates.Add($dir) }
        }
}

$unique = New-Object System.Collections.Generic.List[string]
foreach ($dir in $candidates) {
    $already = $false
    foreach ($seen in $unique) { if ($seen -ieq $dir) { $already = $true } }
    if (-not $already) { $unique.Add($dir) }
}
$oldDirs = New-Object System.Collections.Generic.List[string]
foreach ($dir in $unique) {
    if (Test-SameOrInside $dir $WorkerDir) { continue }          # folder baru sendiri / di dalamnya
    if (Test-SameOrInside $WorkerDir $dir) {                       # folder baru ada DI DALAM folder lama
        Write-Host "Dilewati (folder baru ada di dalamnya): $dir" -ForegroundColor Yellow
        continue
    }
    $oldDirs.Add($dir)
}

if ($oldDirs.Count -eq 0) {
    Write-Host "Tidak ada folder worker lama yang ditemukan."
} else {
    Write-Host ""
    Write-Host "Folder worker lama yang ditemukan:" -ForegroundColor Cyan
    foreach ($dir in $oldDirs) {
        $mark = ""
        if ($activeDir -and $dir -ieq $activeDir) { $mark = "  <- yang selama ini jalan otomatis" }
        Write-Host "  $dir$mark"
    }
}

# 3) Salin .env (berisi secret key) dari worker lama bila folder baru belum punya.
Write-Host ""
$newEnv = Join-Path $WorkerDir ".env"
if (Test-Path -LiteralPath $newEnv) {
    Write-Host "Folder baru sudah punya .env, tidak disalin."
} else {
    $ordered = @()
    if ($activeDir) { $ordered += $activeDir }
    $ordered += @($oldDirs | Where-Object { -not ($activeDir -and $_ -ieq $activeDir) })
    $source = $null
    foreach ($dir in $ordered) {
        $envFile = Join-Path $dir ".env"
        if ((Test-Path -LiteralPath $envFile) -and
            (Select-String -LiteralPath $envFile -Pattern "^\s*SUPABASE_SECRET_KEY\s*=\s*['""]?[A-Za-z0-9]" -Quiet)) {
            $source = $envFile
            break
        }
    }
    if ($source) {
        Copy-Item -LiteralPath $source -Destination $newEnv
        Write-Host "File .env (secret key) disalin dari: $source" -ForegroundColor Green
    } else {
        Write-Host "Tidak ada .env berisi secret key di worker lama." -ForegroundColor Yellow
        Write-Host "1-INSTALL.bat nanti membuka Notepad: isi SUPABASE_SECRET_KEY dengan Secret key dari"
        Write-Host "Supabase -> Project Settings -> API Keys -> Secret keys (sb_secret_...)."
    }
}

# 4) Hapus folder worker lama, tanya satu per satu.
foreach ($dir in $oldDirs) {
    Write-Host ""
    $answer = Read-Host "Hapus folder worker lama '$dir' ? (Y/N)"
    if ($answer -notmatch '^\s*(y|ya)\s*$') {
        Write-Host "Tidak dihapus."
        continue
    }
    try {
        Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction Stop
    } catch {
        if ($env:ComSpec) { & $env:ComSpec /c "rd /s /q `"$dir`"" 2>$null }
    }
    if (Test-Path -LiteralPath $dir) {
        Write-Host "Gagal menghapus (mungkin masih dibuka). Tutup jendela yang membuka folder itu, lalu hapus manual." -ForegroundColor Red
    } else {
        Write-Host "Dihapus." -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "Selesai. Login WhatsApp worker tetap tersimpan (tidak perlu scan ulang kecuali diminta)." -ForegroundColor Green
Write-Host "Langkah berikutnya di folder ini: 1-INSTALL.bat, lalu 3-TES-SYNC.bat, lalu 4-AKTIFKAN-OTOMATIS.bat"
