@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

title LowPoly Character Creator - One-Click Install and Run
echo ================================================================
echo   LowPoly Character Creator - One-Click Install and Run
echo   100%% Local Windows GPU Studio (No Cloud, No Subscriptions)
echo ================================================================
echo.

call "%~dp0setup.bat" --auto %*
if errorlevel 1 (
    echo.
    echo [ERROR] Setup did not finish cleanly. Please read the message above.
    pause
    exit /b 1
)

call "%~dp0start.bat"
