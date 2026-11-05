@echo off
setlocal

echo ===================================================
echo  DMAcquire - Windows Installer Build Script
echo ===================================================

set "SCRIPT_DIR=%~dp0"

REM 1. Verify / Generate Liquid Style Assets
if not exist "%SCRIPT_DIR%assets\wizard_large.bmp" (
    echo [*] Generating installer liquid assets...
    python "%SCRIPT_DIR%build_assets.py"
    if errorlevel 1 (
        echo [!] Failed to generate installer assets.
        exit /b 1
    )
)

REM 2. Locate Inno Setup Compiler (ISCC.exe)
set "ISCC_PATH="

if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
    goto :FoundCompiler
)

if defined ProgramFiles(x86) (
    if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
        set "ISCC_PATH=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
        goto :FoundCompiler
    )
)

if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=%ProgramFiles%\Inno Setup 6\ISCC.exe"
    goto :FoundCompiler
)

where iscc.exe >nul 2>&1
if %errorlevel% equ 0 (
    set "ISCC_PATH=iscc.exe"
    goto :FoundCompiler
)

echo [!] Inno Setup 6 compiler (ISCC.exe) not found.
echo [*] Please install Inno Setup 6 or ensure ISCC.exe is on your PATH.
exit /b 1

:FoundCompiler
echo [*] Using compiler: "%ISCC_PATH%"
echo [*] Compiling DMAcquire installer...

"%ISCC_PATH%" "%SCRIPT_DIR%DMAcquire.iss"
if errorlevel 1 (
    echo [!] Inno Setup compilation failed.
    exit /b 1
)

echo [*] Installer built successfully in dist\
exit /b 0
