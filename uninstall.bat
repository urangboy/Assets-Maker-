@echo off
setlocal
cd /d "%~dp0"

echo ================================================================
echo   LowPoly Character Creator - Uninstaller
echo ================================================================
echo This will stop running services and remove:
echo   - Desktop shortcut
echo   - runtime\ (venv, Python, Git, ComfyUI)
echo   - models\  (downloaded AI weights)
echo.
set /p "CONFIRM=Are you sure you want to uninstall? [y/N]: "
if /I not "%CONFIRM%"=="y" (
    echo Cancelled.
    exit /b 0
)

call "%~dp0stop.bat"

powershell -NoProfile -Command "$d=[Environment]::GetFolderPath('Desktop'); $p=Join-Path $d 'LowPoly Character Creator.lnk'; if (Test-Path $p) { Remove-Item $p -Force }"

if exist "%~dp0runtime" rmdir /s /q "%~dp0runtime"
if exist "%~dp0models" (
    rmdir /s /q "%~dp0models"
    mkdir "%~dp0models"
)

set /p "DEL_OUT=Also delete your generated characters in output\ ? [y/N]: "
if /I "%DEL_OUT%"=="y" (
    if exist "%~dp0output" (
        rmdir /s /q "%~dp0output"
        mkdir "%~dp0output"
    )
)

echo.
echo Uninstall complete. You may now delete this folder if desired.
pause
