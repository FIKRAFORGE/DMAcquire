# DMAcquire Windows Installer Build Script (PowerShell)
[CmdletBinding()]
param()

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$RootDir = Split-Path -Parent $ScriptDir
$AssetDir = Join-Path $ScriptDir "assets"

Write-Host "===================================================" -ForegroundColor Cyan
Write-Host " DMAcquire - Windows Installer Build Script" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

# 1. Check assets
if (-not (Test-Path (Join-Path $AssetDir "wizard_large.bmp"))) {
    Write-Host "[*] Generating installer visual assets..." -ForegroundColor Yellow
    & python (Join-Path $ScriptDir "build_assets.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to generate installer assets."
        exit 1
    }
}

# 2. Locate ISCC.exe
$IsccCandidates = @(
    "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
)

$IsccPath = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $IsccPath) {
    $Command = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($Command) {
        $IsccPath = $Command.Source
    }
}

if (-not $IsccPath) {
    Write-Error "Inno Setup 6 compiler (ISCC.exe) was not found. Please install Inno Setup 6."
    exit 1
}

Write-Host "[*] Inno Setup compiler: $IsccPath" -ForegroundColor Green

# 2b. Safety guard: ensure dist\DMAcquire.exe is the real application binary and NOT a nested Inno Setup installer
$AppExePath = Join-Path $RootDir "dist\DMAcquire.exe"
if (-not (Test-Path $AppExePath)) {
    Write-Error "Application binary not found at $AppExePath. Build DMAcquire.exe with PyInstaller first."
    exit 1
}
$RawBytes = [System.IO.File]::ReadAllBytes($AppExePath)
$AsciiView = [System.Text.Encoding]::ASCII.GetString($RawBytes)
if ($AsciiView.Contains("Inno Setup Setup Data")) {
    Write-Error "ABORTED: $AppExePath is an Inno Setup installer, not the compiled DMAcquire application binary!"
    exit 1
}

Write-Host "[*] Compiling installer..." -ForegroundColor Yellow

$IssFile = Join-Path $ScriptDir "DMAcquire.iss"
& $IsccPath $IssFile

if ($LASTEXITCODE -eq 0) {
    Write-Host "[*] Build completed successfully." -ForegroundColor Green
} else {
    Write-Error "Inno Setup compilation failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}
