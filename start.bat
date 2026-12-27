@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "LOGS_DIR=%~dp0logs"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"
set "COMFY_LOG=%LOGS_DIR%\comfyui.log"
set "UI_LOG=%LOGS_DIR%\ui.log"

set "VENV_PY=%~dp0runtime\venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo First-time setup has not run yet! Running setup.bat now...
    call "%~dp0setup.bat" --auto
    if errorlevel 1 exit /b 1
)

rem Detect VRAM flag via temp file redirect (avoids cmd.exe for /f quote-stripping bugs)
set "VRAM_TMP=%LOGS_DIR%\.vram_flag.tmp"
"%VENV_PY%" -m app.hardware --vram-flag > "%VRAM_TMP%" 2>nul
set "VRAM_FLAG="
if exist "%VRAM_TMP%" set /p VRAM_FLAG=<"%VRAM_TMP%"
if exist "%VRAM_TMP%" del /q "%VRAM_TMP%" >nul 2>&1
if /i not "%VRAM_FLAG%"=="--cpu" if /i not "%VRAM_FLAG%"=="--lowvram" if /i not "%VRAM_FLAG%"=="--normalvram" if /i not "%VRAM_FLAG%"=="--highvram" set "VRAM_FLAG=--normalvram"

rem Start ComfyUI only if not already responding on port 8188
powershell -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:8188/system_stats' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo Starting ComfyUI local engine (%VRAM_FLAG%) in a visible window...
    echo All ComfyUI output is saved to: logs\comfyui.log
    if exist "%~dp0runtime\ComfyUI\main.py" (
        rem cmd /k keeps the visible window open if ComfyUI crashes so the traceback stays readable
        start "ComfyUI Local Engine" cmd /k ""%VENV_PY%" -m app.comfy_launcher --run --vram-flag=%VRAM_FLAG%"
    ) else (
        echo [WARN] ComfyUI folder not found at runtime\ComfyUI\main.py. Run setup.bat to install ComfyUI.
    )

    echo Waiting for ComfyUI backend (timeout 90s)...
    "%VENV_PY%" -m app.comfy_launcher --wait --timeout 90
    if errorlevel 1 (
        echo.
        echo [WARN] ComfyUI did not come online yet.
        echo Check the visible "ComfyUI Local Engine" window and logs\comfyui.log for details.
        echo Opening the Studio UI anyway so you can inspect the last 10 log lines or click Restart ComfyUI.
        echo.
    )
) else (
    echo [OK] ComfyUI is already running at http://127.0.0.1:8188
)

rem Start Studio UI only if port 7860 is not already responding
powershell -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:7860/api/state' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo Starting LowPoly Character Creator Studio UI on http://127.0.0.1:7860 ...
    start "LowPoly Character Creator UI" cmd /k ""%VENV_PY%" -u -m uvicorn app.server:app --host 127.0.0.1 --port 7860"
    powershell -NoProfile -Command "$i=0; while ($i -lt 20) { try { Invoke-RestMethod -Uri 'http://127.0.0.1:7860/api/state' -TimeoutSec 1 | Out-Null; exit 0 } catch { Start-Sleep -Milliseconds 500; $i++ } }; exit 1"
    if errorlevel 1 (
        echo [WARN] UI server did not respond on http://127.0.0.1:7860 within 10s. Check the UI console window.
    )
) else (
    echo [OK] Studio UI is already running at http://127.0.0.1:7860
)

start "" "http://127.0.0.1:7860"
echo.
echo App is running at http://127.0.0.1:7860
echo ComfyUI log: logs\comfyui.log
echo Double-click stop.bat anytime to cleanly stop both services (ports 7860 and 8188).
