@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "LOGS_DIR=%~dp0logs"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"
set "SETUP_LOG=%LOGS_DIR%\setup.log"
set "PYTHONUNBUFFERED=1"
set "PYTHONIOENCODING=utf-8"

echo ================================================================>> "%SETUP_LOG%"
echo [%DATE% %TIME%] setup.bat started (args: %*)>> "%SETUP_LOG%"
echo ================================================================>> "%SETUP_LOG%"

echo [1/5] Checking Git...
echo [%DATE% %TIME%] [1/5] Checking Git...>> "%SETUP_LOG%"
where git >nul 2>&1
if not errorlevel 1 goto :git_ok
if exist "%~dp0runtime\git\cmd\git.exe" (
    set "PATH=%~dp0runtime\git\cmd;%PATH%"
    goto :git_ok
)
echo Git not found. Installing Git automatically...
echo [%DATE% %TIME%] Git not found; attempting automatic install...>> "%SETUP_LOG%"
where winget >nul 2>&1
if errorlevel 1 goto :download_mingit
winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements >> "%SETUP_LOG%" 2>&1
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[1/5] Installing Git via winget"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)
set "PATH=%~dp0runtime\git\cmd;%PATH%"
goto :git_ok

:download_mingit
echo Downloading portable MinGit...
if not exist "%~dp0runtime\git" mkdir "%~dp0runtime\git"
set "MINGIT_ZIP=%~dp0runtime\mingit.zip"
set "MINGIT_DIR=%~dp0runtime\git"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; Invoke-WebRequest -Uri 'https://github.com/git-for-windows/git/releases/download/v2.47.1.windows.1/MinGit-2.47.1-64-bit.zip' -OutFile $env:MINGIT_ZIP; Expand-Archive -Path $env:MINGIT_ZIP -DestinationPath $env:MINGIT_DIR -Force; Remove-Item $env:MINGIT_ZIP -Force" >> "%SETUP_LOG%" 2>&1
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[1/5] Downloading portable MinGit"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)
set "PATH=%~dp0runtime\git\cmd;%PATH%"

:git_ok
echo [2/5] Checking Python 3.10 - 3.12...
echo [%DATE% %TIME%] [2/5] Checking Python 3.10 - 3.12...>> "%SETUP_LOG%"
set "PY_EXE="
set "PY_VER_TMP=%LOGS_DIR%\.py_ver.tmp"
for %%P in (python python3) do if not defined PY_EXE call :check_py %%P

if defined PY_EXE goto :py_ok
if exist "%~dp0runtime\python\python.exe" (
    set "PY_EXE=%~dp0runtime\python\python.exe"
    goto :py_ok
)
echo Compatible Python 3.12 not found. Downloading standalone Python 3.12...
echo [%DATE% %TIME%] Downloading standalone Python 3.12...>> "%SETUP_LOG%"
if not exist "%~dp0runtime\python" mkdir "%~dp0runtime\python"
set "PY_TAR=%~dp0runtime\py.tar.gz"
set "PY_DIR=%~dp0runtime\python"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; Invoke-WebRequest -Uri 'https://github.com/astral-sh/python-build-standalone/releases/download/20250115/cpython-3.12.8+20250115-x86_64-pc-windows-msvc-install_only.tar.gz' -OutFile $env:PY_TAR; tar -xzf $env:PY_TAR -C $env:PY_DIR --strip-components=1; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; Remove-Item $env:PY_TAR -Force" >> "%SETUP_LOG%" 2>&1
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[2/5] Downloading standalone Python 3.12"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)
set "PY_EXE=%~dp0runtime\python\python.exe"

:py_ok
echo Using Python: %PY_EXE%
echo [%DATE% %TIME%] Using Python: %PY_EXE%>> "%SETUP_LOG%"

echo [3/5] Creating local virtual environment in runtime\venv...
echo [%DATE% %TIME%] [3/5] Creating virtual environment...>> "%SETUP_LOG%"
if not exist "%~dp0runtime\venv\Scripts\python.exe" (
    "%PY_EXE%" -m venv "%~dp0runtime\venv" >> "%SETUP_LOG%" 2>&1
    set "LAST_RC=%ERRORLEVEL%"
    if not "%LAST_RC%"=="0" (
        set "FAILED_STEP=[3/5] Creating runtime\venv"
        set "ERR_CODE=%LAST_RC%"
        goto :fail
    )
)

set "VENV_PY=%~dp0runtime\venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [ERROR] Virtual environment python not found at %VENV_PY%
    set "FAILED_STEP=[3/5] Verifying runtime\venv\Scripts\python.exe"
    set "ERR_CODE=1"
    goto :fail
)

echo Upgrading pip...
echo [%DATE% %TIME%] Upgrading pip...>> "%SETUP_LOG%"
powershell -NoProfile -Command "$ErrorActionPreference='Continue'; & $env:VENV_PY -m pip install --upgrade pip 2>&1 | Tee-Object -FilePath $env:SETUP_LOG -Append; exit $LASTEXITCODE"
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[3/5] Upgrading pip"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)

echo [4/5] Checking NVIDIA GPU and installing PyTorch CUDA...
echo [%DATE% %TIME%] [4/5] Checking NVIDIA GPU and installing PyTorch CUDA...>> "%SETUP_LOG%"
"%VENV_PY%" -c "import torch; assert torch.cuda.is_available()" >nul 2>&1
if not errorlevel 1 (
    echo PyTorch CUDA is already installed.
    echo [%DATE% %TIME%] PyTorch CUDA already installed.>> "%SETUP_LOG%"
    goto :install_reqs
)

where nvidia-smi >nul 2>&1
if errorlevel 1 goto :install_cpu_torch

echo NVIDIA GPU detected! Installing PyTorch with CUDA 12.6...
echo [%DATE% %TIME%] Installing PyTorch CUDA 12.6...>> "%SETUP_LOG%"
powershell -NoProfile -Command "$ErrorActionPreference='Continue'; & $env:VENV_PY -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126 2>&1 | Tee-Object -FilePath $env:SETUP_LOG -Append; exit $LASTEXITCODE"
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[4/5] Installing PyTorch CUDA 12.6"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)
goto :install_reqs

:install_cpu_torch
echo [WARN] nvidia-smi not found. Installing CPU fallback PyTorch...
echo [%DATE% %TIME%] Installing CPU fallback PyTorch...>> "%SETUP_LOG%"
powershell -NoProfile -Command "$ErrorActionPreference='Continue'; & $env:VENV_PY -m pip install torch torchvision torchaudio 2>&1 | Tee-Object -FilePath $env:SETUP_LOG -Append; exit $LASTEXITCODE"
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[4/5] Installing CPU fallback PyTorch"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)

:install_reqs
echo Installing app requirements from requirements.txt...
echo [%DATE% %TIME%] Installing requirements.txt...>> "%SETUP_LOG%"
set "REQ_FILE=%~dp0requirements.txt"
powershell -NoProfile -Command "$ErrorActionPreference='Continue'; & $env:VENV_PY -m pip install -r $env:REQ_FILE 2>&1 | Tee-Object -FilePath $env:SETUP_LOG -Append; exit $LASTEXITCODE"
set "LAST_RC=%ERRORLEVEL%"
if not "%LAST_RC%"=="0" (
    set "FAILED_STEP=[4/5] Installing requirements.txt"
    set "ERR_CODE=%LAST_RC%"
    goto :fail
)

echo [5/5] Installing ComfyUI, custom nodes, and downloading selected model tier...
echo [%DATE% %TIME%] [5/5] Running app.setup_runner %*>> "%SETUP_LOG%"
"%VENV_PY%" -u -m app.setup_runner %*
set "ERR_CODE=%ERRORLEVEL%"
if not "%ERR_CODE%"=="0" (
    set "FAILED_STEP=[5/5] app.setup_runner"
    goto :fail
)

echo.
echo [OK] setup.bat finished successfully. Full log: logs\setup.log
echo [%DATE% %TIME%] [OK] setup.bat finished successfully.>> "%SETUP_LOG%"
exit /b 0

:check_py
where %1 >nul 2>&1
if errorlevel 1 exit /b 0
%1 -c "import sys; print('OK' if (3,10) <= sys.version_info[:2] <= (3,12) else 'NO')" > "%PY_VER_TMP%" 2>nul
set "PY_OK="
if exist "%PY_VER_TMP%" set /p PY_OK=<"%PY_VER_TMP%"
if exist "%PY_VER_TMP%" del /q "%PY_VER_TMP%" >nul 2>&1
if /i "%PY_OK%"=="OK" set "PY_EXE=%1"
exit /b 0

:fail
if not defined ERR_CODE set "ERR_CODE=1"
if "%ERR_CODE%"=="0" set "ERR_CODE=1"
echo.
echo ================================================================
echo [ERROR] Setup failed at: %FAILED_STEP% (exit code %ERR_CODE%)
echo Full setup log: %SETUP_LOG%
echo ================================================================
echo [%DATE% %TIME%] [ERROR] Setup failed at: %FAILED_STEP% (exit code %ERR_CODE%)>> "%SETUP_LOG%"
if exist "%SETUP_LOG%" (
    echo.
    echo --- Last 20 lines of logs\setup.log ---
    powershell -NoProfile -Command "Get-Content -LiteralPath $env:SETUP_LOG -Tail 20"
    echo ---------------------------------------
)
if not defined LPCC_NO_SETUP_PAUSE (
    echo.
    pause
)
exit /b %ERR_CODE%
