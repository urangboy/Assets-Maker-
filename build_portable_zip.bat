@echo off
setlocal
cd /d "%~dp0"

set /p APP_VER=<VERSION
set "OUT_DIR=%~dp0dist"
set "STAGE_DIR=%~dp0build\portable_stage"
set "ZIP_FILE=%OUT_DIR%\LowPolyCharacterCreator-v%APP_VER%-Portable-Windows.zip"

if exist "%STAGE_DIR%" rmdir /s /q "%STAGE_DIR%"
mkdir "%STAGE_DIR%"
mkdir "%OUT_DIR%" >nul 2>&1

echo Packaging portable Windows release v%APP_VER%...
robocopy "%~dp0." "%STAGE_DIR%" /E /XD .git runtime models output dist build __pycache__ .pytest_cache /XF *.zip *.exe *.log >nul
mkdir "%STAGE_DIR%\models" >nul 2>&1
mkdir "%STAGE_DIR%\output" >nul 2>&1

powershell -NoProfile -Command "Compress-Archive -Path '%STAGE_DIR%\*' -DestinationPath '%ZIP_FILE%' -Force"
rmdir /s /q "%STAGE_DIR%"

echo Created portable release: %ZIP_FILE%
pause
