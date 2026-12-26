@echo off
setlocal
echo Stopping LowPoly Character Creator UI and ComfyUI Engine...

powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*app.server*' -or $_.CommandLine -like '*ComfyUI*main.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo Done! All local services stopped cleanly.
timeout /t 2 /nobreak >nul
