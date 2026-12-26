@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "VENV_PY=%~dp0runtime\venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo First-time setup has not run yet! Running setup.bat now...
    call "%~dp0setup.bat" --auto
    if errorlevel 1 exit /b 1
)

for /f "delims=" %%F in ('"%VENV_PY%" -c "from app.hardware import detect_hardware; print(detect_hardware().comfy_vram_mode)"') do set "VRAM_FLAG=%%F"
if "%VRAM_FLAG%"=="" set "VRAM_FLAG=--normalvram"

echo Starting ComfyUI local engine (%VRAM_FLAG%)...
if exist "%~dp0runtime\ComfyUI\main.py" (
    start "ComfyUI Local Engine" /MIN "%VENV_PY%" "%~dp0runtime\ComfyUI\main.py" --listen 127.0.0.1 --port 8188 --preview-method auto %VRAM_FLAG%
) else (
    echo [WARN] ComfyUI folder not found. Run setup.bat to install ComfyUI.
)

echo Waiting briefly for ComfyUI backend...
powershell -NoProfile -Command "$i=0; while ($i -lt 25) { try { Invoke-RestMethod -Uri 'http://127.0.0.1:8188/system_stats' -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1; $i++ } }"

echo Starting LowPoly Character Creator Studio UI on http://127.0.0.1:7860 ...
start "LowPoly Character Creator UI" /MIN "%VENV_PY%" -m uvicorn app.server:app --host 127.0.0.1 --port 7860

timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:7860"
echo.
echo App is running at http://127.0.0.1:7860
echo Double-click stop.bat anytime to close both background services.
