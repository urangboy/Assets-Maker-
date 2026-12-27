@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

echo Stopping LowPoly Character Creator UI (port 7860) and ComfyUI Engine (port 8188)...

set "LOGS_DIR=%~dp0logs"

rem 1. Stop recorded PID trees if present
for %%F in ("%LOGS_DIR%\comfyui.pid" "%LOGS_DIR%\ui.pid") do (
    if exist "%%~F" (
        set "TARGET_PID="
        set /p TARGET_PID=<"%%~F"
        if defined TARGET_PID (
            taskkill /PID !TARGET_PID! /T /F >nul 2>&1
        )
        del /q "%%~F" >nul 2>&1
    )
)

rem 2. Stop processes by command line match (including cmd /k launcher wrappers)
powershell -NoProfile -Command ^
  "Get-CimInstance Win32_Process | Where-Object { " ^
  "  $_.CommandLine -like '*app.server*' -or " ^
  "  $_.CommandLine -like '*app.comfy_launcher*' -or " ^
  "  $_.CommandLine -like '*ComfyUI*main.py*' " ^
  "} | ForEach-Object { if ($_.ProcessId -ne $PID) { taskkill /PID $_.ProcessId /T /F | Out-Null } }"

rem 3. Stop any remaining process listening on TCP ports 7860 or 8188
powershell -NoProfile -Command ^
  "$ports = 7860, 8188; " ^
  "foreach ($p in $ports) { " ^
  "  $pids = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique; " ^
  "  foreach ($id in $pids) { if ($id -gt 0) { taskkill /PID $id /T /F | Out-Null } } " ^
  "}"

timeout /t 1 /nobreak >nul

rem 4. Verify ports 7860 and 8188 are free
powershell -NoProfile -Command ^
  "$busy = @(); " ^
  "foreach ($p in 7860, 8188) { " ^
  "  $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue; " ^
  "  if ($c) { $busy += \"$p (PID $($c[0].OwningProcess))\" } " ^
  "}; " ^
  "if ($busy.Count -gt 0) { Write-Host ('[WARN] Still listening on: ' + ($busy -join ', ')); exit 1 } " ^
  "else { Write-Host '[OK] Ports 7860 and 8188 are free.' ; exit 0 }"

timeout /t 2 /nobreak >nul
