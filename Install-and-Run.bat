@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "LOGS_DIR=%~dp0logs"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"
set "SETUP_LOG=%LOGS_DIR%\setup.log"

title LowPoly Character Creator - One-Click Install and Run
echo ================================================================
echo   LowPoly Character Creator - One-Click Install and Run
echo   100%% Local Windows GPU Studio (No Cloud, No Subscriptions)
echo   Setup log: logs\setup.log
echo ================================================================
echo.

echo [%DATE% %TIME%] Install-and-Run.bat started (args: %*)>> "%SETUP_LOG%"
set "LPCC_NO_SETUP_PAUSE=1"
call "%~dp0setup.bat" --auto %*
set "SETUP_EXIT=%ERRORLEVEL%"
set "LPCC_NO_SETUP_PAUSE="

if not "%SETUP_EXIT%"=="0" (
    echo.
    echo ================================================================
    echo [ERROR] Setup failed with exit code %SETUP_EXIT%.
    echo start.bat was NOT launched because setup did not finish cleanly.
    echo Full setup log: %SETUP_LOG%
    echo ================================================================
    echo [%DATE% %TIME%] [ERROR] Install-and-Run.bat aborted; setup exited %SETUP_EXIT%.>> "%SETUP_LOG%"
    if exist "%SETUP_LOG%" (
        echo.
        echo --- Last 20 lines of logs\setup.log ---
        powershell -NoProfile -Command "Get-Content -LiteralPath $env:SETUP_LOG -Tail 20"
        echo ---------------------------------------
    )
    echo.
    pause
    exit /b %SETUP_EXIT%
)

echo.
echo [OK] Setup completed cleanly! Starting LowPoly Character Creator...
echo [%DATE% %TIME%] [OK] Setup completed cleanly; launching start.bat...>> "%SETUP_LOG%"
call "%~dp0start.bat"
set "START_EXIT=%ERRORLEVEL%"
if not "%START_EXIT%"=="0" (
    echo.
    echo [ERROR] start.bat exited with code %START_EXIT%.
    echo Check logs\comfyui.log and logs\setup.log for details.
    pause
    exit /b %START_EXIT%
)
exit /b 0
