@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo [1/5] Checking Git...
where git >nul 2>&1
if errorlevel 1 (
    if exist "%~dp0runtime\git\cmd\git.exe" (
        set "PATH=%~dp0runtime\git\cmd;%PATH%"
    ) else (
        echo Git not found. Installing Git automatically...
        where winget >nul 2>&1
        if not errorlevel 1 (
            winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
        ) else (
            echo Downloading portable MinGit...
            mkdir "%~dp0runtime\git" >nul 2>&1
            powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/git-for-windows/git/releases/download/v2.47.1.windows.1/MinGit-2.47.1-64-bit.zip' -OutFile '%~dp0runtime\mingit.zip'; Expand-Archive -Path '%~dp0runtime\mingit.zip' -DestinationPath '%~dp0runtime\git' -Force; Remove-Item '%~dp0runtime\mingit.zip'"
        )
        set "PATH=%~dp0runtime\git\cmd;%PATH%"
    )
)

echo [2/5] Checking Python 3.10 - 3.12...
set "PY_EXE="
for %%P in (python python3) do (
    where %%P >nul 2>&1
    if not errorlevel 1 (
        for /f "tokens=2 delims= " %%V in ('%%P --version 2^>^&1') do (
            for /f "tokens=1,2 delims=." %%A in ("%%V") do (
                if %%A==3 if %%B GEQ 10 if %%B LEQ 12 (
                    set "PY_EXE=%%P"
                )
            )
        )
    )
)

if "%PY_EXE%"=="" (
    if exist "%~dp0runtime\python\python.exe" (
        set "PY_EXE=%~dp0runtime\python\python.exe"
    ) else (
        echo Compatible Python 3.12 not found. Downloading standalone Python 3.12...
        mkdir "%~dp0runtime\python" >nul 2>&1
        powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/astral-sh/python-build-standalone/releases/download/20250115/cpython-3.12.8+20250115-x86_64-pc-windows-msvc-install_only.tar.gz' -OutFile '%~dp0runtime\py.tar.gz'; tar -xzf '%~dp0runtime\py.tar.gz' -C '%~dp0runtime\python' --strip-components=1; Remove-Item '%~dp0runtime\py.tar.gz'"
        set "PY_EXE=%~dp0runtime\python\python.exe"
    )
)

echo [3/5] Creating local virtual environment in runtime\venv...
if not exist "%~dp0runtime\venv\Scripts\python.exe" (
    "%PY_EXE%" -m venv "%~dp0runtime\venv"
    if errorlevel 1 (
        echo [ERROR] Could not create Python virtual environment.
        exit /b 1
    )
)

set "VENV_PY=%~dp0runtime\venv\Scripts\python.exe"
"%VENV_PY%" -m pip install --upgrade pip

echo [4/5] Checking NVIDIA GPU and installing PyTorch CUDA...
"%VENV_PY%" -c "import torch; assert torch.cuda.is_available()" >nul 2>&1
if errorlevel 1 (
    where nvidia-smi >nul 2>&1
    if not errorlevel 1 (
        echo NVIDIA GPU detected! Installing PyTorch with CUDA 12.6...
        "%VENV_PY%" -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126
    ) else (
        echo [WARN] nvidia-smi not found. Installing CPU fallback PyTorch...
        "%VENV_PY%" -m pip install torch torchvision torchaudio
    )
)

"%VENV_PY%" -m pip install -r "%~dp0requirements.txt"

echo [5/5] Installing ComfyUI, custom nodes, and downloading selected model tier...
"%VENV_PY%" -m app.setup_runner %*
exit /b %ERRORLEVEL%
