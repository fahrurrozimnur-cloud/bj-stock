# Optimus Catalog Worker - instalasi Windows
# Dijalankan lewat 1-INSTALL.bat. Memasang Python (bila belum ada), membuat
# virtualenv di folder worker\.venv, memasang dependensi, dan menyiapkan .env.
$ErrorActionPreference = "Stop"
$WorkerDir = Split-Path -Parent $PSScriptRoot
Set-Location $WorkerDir
Write-Host ""
Write-Host "=== Optimus Catalog Worker: instalasi ===" -ForegroundColor Magenta

function Find-Python {
    $candidates = @(
        @{ Cmd = "py"; Args = @("-3") },
        @{ Cmd = "python"; Args = @() }
    )
    foreach ($c in $candidates) {
        if (Get-Command $c.Cmd -ErrorAction SilentlyContinue) {
            try {
                $version = & $c.Cmd @($c.Args + @("--version")) 2>&1 | Out-String
                if ($version -match "Python 3\.(\d+)" -and [int]$Matches[1] -ge 10) { return $c }
            } catch { }
        }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    Write-Host "Python 3.10+ belum terpasang. Memasang Python 3.12 lewat winget..." -ForegroundColor Yellow
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host "winget tidak tersedia. Pasang Python manual dari https://www.python.org/downloads/ (centang 'Add python.exe to PATH'), lalu jalankan 1-INSTALL.bat lagi." -ForegroundColor Red
        exit 1
    }
    winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
    $py = Find-Python
    if (-not $py) {
        Write-Host "Python sudah dipasang tapi belum terbaca. Tutup jendela ini, lalu jalankan 1-INSTALL.bat sekali lagi." -ForegroundColor Yellow
        exit 1
    }
}
Write-Host "Python: $(& $py.Cmd @($py.Args + @('--version')))"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Membuat virtualenv .venv ..."
    & $py.Cmd @($py.Args + @("-m", "venv", ".venv"))
}
$venvPython = Join-Path $WorkerDir ".venv\Scripts\python.exe"
Write-Host "Memasang dependensi (websockets, Pillow) ..."
& $venvPython -m pip install --disable-pip-version-check --quiet --upgrade pip
& $venvPython -m pip install --disable-pip-version-check --quiet -r requirements.txt

$chrome = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if ($chrome) { Write-Host "Browser: $chrome" } else { Write-Host "Chrome/Edge tidak ditemukan. Pasang Google Chrome dulu." -ForegroundColor Red }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ""
    Write-Host "File .env dibuat. Notepad akan terbuka:" -ForegroundColor Yellow
    Write-Host "  isi SUPABASE_SECRET_KEY dengan Secret key Supabase (sb_secret_...), lalu Save dan tutup Notepad." -ForegroundColor Yellow
    Start-Process notepad.exe -ArgumentList (Join-Path $WorkerDir ".env") -Wait
}

Write-Host ""
Write-Host "=== Cek konfigurasi ===" -ForegroundColor Magenta
& $venvPython -m optimus_worker check
Write-Host ""
Write-Host "Instalasi selesai. Langkah berikutnya: jalankan 2-LOGIN-WHATSAPP.bat" -ForegroundColor Green
