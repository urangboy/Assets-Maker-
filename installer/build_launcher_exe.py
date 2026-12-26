"""Builds a standalone Windows .exe launcher using built-in Windows IExpress (or portable ZIP)."""

from __future__ import annotations

import platform
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
VERSION = (ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip()


def build_portable_zip() -> Path:
    dist_dir = ROOT_DIR / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dist_dir / f"LowPolyCharacterCreator-v{VERSION}-Portable.zip"

    exclude_dirs = {".git", "runtime", "models", "output", "dist", "build", "__pycache__", ".pytest_cache"}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT_DIR.rglob("*")):
            if any(part in exclude_dirs for part in path.relative_to(ROOT_DIR).parts):
                continue
            if path.is_file():
                zf.write(path, arcname=f"LowPolyCharacterCreator/{path.relative_to(ROOT_DIR).as_posix()}")
        zf.writestr("LowPolyCharacterCreator/models/.gitkeep", "")
        zf.writestr("LowPolyCharacterCreator/output/.gitkeep", "")
    return zip_path


def build_windows_iexpress_exe() -> Path | None:
    """Create a tiny native Windows .exe wrapper around Install-and-Run.bat using built-in iexpress.exe."""
    if platform.system() != "Windows":
        print("Skipping Windows IExpress .exe compilation (not running on Windows).")
        return None
    iexpress = shutil.which("iexpress.exe") or r"C:\Windows\System32\iexpress.exe"
    if not Path(iexpress).exists():
        print("iexpress.exe not found on this Windows system.")
        return None

    dist_dir = ROOT_DIR / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    exe_out = dist_dir / f"LowPolyCharacterCreator-v{VERSION}-InstallAndRun.exe"
    sed_path = ROOT_DIR / "build" / "launcher.sed"
    sed_path.parent.mkdir(parents=True, exist_ok=True)

    sed_content = f"""[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=0
HideExtractAnimation=1
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=%InstallPrompt%
DisplayLicense=%DisplayLicense%
FinishMessage=%FinishMessage%
TargetName={exe_out}
FriendlyName=LowPoly Character Creator
AppLaunched=cmd.exe /c Install-and-Run.bat
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
SourceFiles=SourceFiles
[Strings]
InstallPrompt=
DisplayLicense=
FinishMessage=
[SourceFiles]
SourceFiles0={ROOT_DIR}
[SourceFiles0]
Install-and-Run.bat=
"""
    sed_path.write_text(sed_content, encoding="utf-8")
    subprocess.check_call([iexpress, "/N", str(sed_path)])
    return exe_out


if __name__ == "__main__":
    zp = build_portable_zip()
    print("Portable ZIP created:", zp)
    exe = build_windows_iexpress_exe()
    if exe:
        print("Windows EXE launcher created:", exe)
