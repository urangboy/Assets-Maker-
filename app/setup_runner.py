"""Installer helper run by setup.bat / Install-and-Run.bat to install ComfyUI, nodes, model paths, and tiers.

All console output, subprocess output (git/pip/PowerShell), progress milestones,
and any crash traceback are saved live to logs/setup.log on every run.
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from .config import COMFY_DIR, LOGS_DIR, ROOT_DIR, RUNTIME_DIR, SETUP_LOG_FILE, ensure_runtime_dirs
from .downloader import ModelDownloader
from .hardware import detect_hardware
from .models_manifest import TIERS_2D, TIERS_3D


CUSTOM_NODES = [
    ("ComfyUI_IPAdapter_plus", "https://github.com/cubiq/ComfyUI_IPAdapter_plus.git"),
    ("comfyui_controlnet_aux", "https://github.com/Fannovel16/comfyui_controlnet_aux.git"),
]


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _configure_stdio_utf8() -> None:
    """Prevent UnicodeEncodeError on Windows cp1252 consoles during setup."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _log_line(message: str = "", log_file: Path = SETUP_LOG_FILE, console: bool = True) -> None:
    """Write a line to logs/setup.log immediately (and optionally print to console)."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    text = f"{message}\n"
    try:
        with open(log_file, "a", encoding="utf-8", errors="replace") as fh:
            fh.write(text)
            fh.flush()
    except OSError:
        pass
    if console:
        try:
            print(message, flush=True)
        except Exception:
            pass


def _read_log_tail(log_file: Path = SETUP_LOG_FILE, lines: int = 20) -> list[str]:
    if not log_file.exists():
        return []
    try:
        content = log_file.read_text(encoding="utf-8", errors="replace")
        return [ln.rstrip("\r\n") for ln in content.splitlines() if ln.strip()][-lines:]
    except Exception as exc:
        return [f"[error reading {log_file.name}: {exc}]"]


def _run(cmd: list[str], cwd: Path | None = None, log_file: Path = SETUP_LOG_FILE) -> None:
    """Run a subprocess, streaming stdout+stderr live to console AND logs/setup.log."""
    cmd_str = " ".join(cmd)
    _log_line(f"[{_timestamp()}] [setup] Running: {cmd_str}", log_file=log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    )
    assert proc.stdout is not None
    with proc.stdout, open(log_file, "a", encoding="utf-8", errors="replace") as fh:
        for line in proc.stdout:
            try:
                sys.stdout.write(line)
                sys.stdout.flush()
            except Exception:
                pass
            fh.write(line)
            fh.flush()

    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Command failed with exit code {rc}: {cmd_str}")


def write_extra_model_paths_yaml() -> Path:
    COMFY_DIR.mkdir(parents=True, exist_ok=True)
    yaml_path = COMFY_DIR / "extra_model_paths.yaml"
    base_str = str(ROOT_DIR.resolve()).replace("\\", "/")
    content = f"""lowpoly_character_creator:
    base_path: "{base_str}"
    is_default: true
    checkpoints: models/checkpoints/
    loras: models/loras/
    vae: models/vae/
    diffusion_models: models/diffusion_models/
    clip_vision: models/clip_vision/
    controlnet: models/controlnet/
    ipadapter: models/ipadapter/
    background_removal: models/background_removal/
"""
    yaml_path.write_text(content, encoding="utf-8")
    return yaml_path


def install_comfyui(skip_pip: bool = False, log_file: Path = SETUP_LOG_FILE) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if not (COMFY_DIR / "main.py").exists():
        _run(
            ["git", "clone", "--depth", "1", "https://github.com/Comfy-Org/ComfyUI.git", str(COMFY_DIR)],
            log_file=log_file,
        )
    else:
        _log_line("[setup] ComfyUI already cloned; skipping clone.", log_file=log_file)

    req = COMFY_DIR / "requirements.txt"
    if not skip_pip and req.exists():
        _run([sys.executable, "-m", "pip", "install", "--upgrade", "-r", str(req)], log_file=log_file)

    nodes_dir = COMFY_DIR / "custom_nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    for name, url in CUSTOM_NODES:
        dest = nodes_dir / name
        if not dest.exists():
            _run(["git", "clone", "--depth", "1", url, str(dest)], log_file=log_file)
        node_req = dest / "requirements.txt"
        if not skip_pip and node_req.exists():
            _run([sys.executable, "-m", "pip", "install", "-r", str(node_req)], log_file=log_file)

    yaml_path = write_extra_model_paths_yaml()
    _log_line(f"[setup] Wrote ComfyUI model paths config: {yaml_path}", log_file=log_file)


def create_windows_desktop_shortcut(log_file: Path = SETUP_LOG_FILE) -> None:
    if platform.system() != "Windows":
        return
    try:
        start_bat = str((ROOT_DIR / "start.bat").resolve()).replace("'", "''")
        workdir = str(ROOT_DIR.resolve()).replace("'", "''")
        ps_cmd = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desktop = [Environment]::GetFolderPath('Desktop'); "
            "$sc = $ws.CreateShortcut((Join-Path $desktop 'LowPoly Character Creator.lnk')); "
            f"$sc.TargetPath = '{start_bat}'; "
            f"$sc.WorkingDirectory = '{workdir}'; "
            "$sc.Description = 'Launch LowPoly Character Creator (Local GPU Studio)'; "
            "$sc.Save()"
        )
        _run(["powershell", "-NoProfile", "-Command", ps_cmd], log_file=log_file)
        _log_line("[setup] Desktop shortcut created: LowPoly Character Creator.lnk", log_file=log_file)
    except Exception as exc:
        _log_line(f"[setup] Warning: Could not create desktop shortcut: {exc}", log_file=log_file)


def _download_with_logging(dl: ModelDownloader, art: object, label_prefix: str, log_file: Path) -> None:
    size_gb = round(art.size_bytes / (1024 ** 3), 2)  # type: ignore[attr-defined]
    name = art.name  # type: ignore[attr-defined]
    lic = art.license_name  # type: ignore[attr-defined]
    _log_line(f" -> {label_prefix}{name} ({size_gb} GB) [{lic}]", log_file=log_file)

    last_pct = -1.0
    last_log_milestone = -1
    last_print_time = 0.0

    def _on_chunk(done: int, tot: int) -> None:
        nonlocal last_pct, last_log_milestone, last_print_time
        pct = min(100.0, done * 100.0 / max(1, tot))
        now = time.monotonic()
        if done >= tot or (pct - last_pct >= 0.5) or (now - last_print_time >= 0.75):
            last_pct = pct
            last_print_time = now
            try:
                print(
                    f"\r    Progress: {pct:5.1f}% ({done // (1024*1024)}/{tot // (1024*1024)} MB)",
                    end="",
                    flush=True,
                )
            except Exception:
                pass
        milestone = int(pct // 25) * 25
        if milestone > last_log_milestone and milestone in (0, 25, 50, 75, 100):
            last_log_milestone = milestone
            _log_line(
                f"    [{_timestamp()}] {name}: {pct:5.1f}% ({done // (1024*1024)}/{tot // (1024*1024)} MB)",
                log_file=log_file,
                console=False,
            )

    dl.download_single_artifact(art, on_chunk=_on_chunk)  # type: ignore[arg-type]
    print(flush=True)
    _log_line(f"    [OK] Downloaded {name} -> {art.local_path}", log_file=log_file)  # type: ignore[attr-defined]


def main(argv: list[str] | None = None) -> int:
    _configure_stdio_utf8()
    parser = argparse.ArgumentParser(description="LowPoly Character Creator Local Setup")
    parser.add_argument("--auto", action="store_true", help="Non-interactive one-click setup")
    parser.add_argument("--tier", choices=list(TIERS_2D.keys()), default=None, help="2D quality tier to download")
    parser.add_argument("--with-3d", action="store_true", help="Also download recommended Phase 2 3D+Rig models")
    parser.add_argument("--no-shortcut", action="store_true", help="Skip desktop shortcut creation")
    parser.add_argument("--dry-run", action="store_true", help="Only inspect hardware and plan downloads")
    args = parser.parse_args(argv)

    log_file = SETUP_LOG_FILE
    ensure_runtime_dirs()
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    _log_line("=" * 64, log_file=log_file)
    _log_line(f"[{_timestamp()}] LowPoly Character Creator - Setup Runner Started", log_file=log_file)
    _log_line(f"  Python:  {sys.executable}", log_file=log_file)
    _log_line(f"  CWD:     {ROOT_DIR}", log_file=log_file)
    _log_line(f"  Args:    {vars(args)}", log_file=log_file)
    _log_line(f"  Log:     {log_file}", log_file=log_file)
    _log_line("=" * 64, log_file=log_file)

    try:
        hw = detect_hardware()
        _log_line(f"  OS:        {hw.os_name}", log_file=log_file)
        _log_line(f"  GPU:       {hw.gpu_name}", log_file=log_file)
        _log_line(f"  VRAM:      {hw.vram_total_gb} GB", log_file=log_file)
        _log_line(f"  Free Disk: {hw.disk_free_gb} GB", log_file=log_file)
        _log_line(f"  Auto Tier: {TIERS_2D[hw.recommended_2d_tier].label}", log_file=log_file)
        _log_line("=" * 64, log_file=log_file)

        chosen_tier = args.tier or hw.recommended_2d_tier
        t2d = TIERS_2D[chosen_tier]
        missing_2d = t2d.missing_artifacts()
        total_gb = round(sum(a.size_bytes for a in missing_2d) / (1024 ** 3), 2)

        if args.dry_run:
            yaml_path = write_extra_model_paths_yaml()
            _log_line(f"[dry-run] Wrote {yaml_path}", log_file=log_file)
            _log_line(
                f"[dry-run] Selected tier={chosen_tier}, missing={len(missing_2d)} files ({total_gb} GB).",
                log_file=log_file,
            )
            return 0

        install_comfyui(log_file=log_file)

        if not args.no_shortcut:
            create_windows_desktop_shortcut(log_file=log_file)

        _log_line(f"\nSelected 2D Tier: {t2d.label} ({t2d.model_name})", log_file=log_file)
        _log_line(f"Files to download: {len(missing_2d)} (~{total_gb} GB total)", log_file=log_file)

        if not args.auto and missing_2d:
            ans = input(f"Download {total_gb} GB now? [Y/n]: ").strip().lower()
            if ans == "n":
                _log_line(
                    "Skipped model download for now. You can download inside the app UI anytime.",
                    log_file=log_file,
                )
                return 0

        dl = ModelDownloader()
        if missing_2d:
            _log_line("\nDownloading models (resume-supported with auto-retry)...", log_file=log_file)
            for art in missing_2d:
                _download_with_logging(dl, art, "", log_file)

        if args.with_3d:
            t3d = TIERS_3D[hw.recommended_3d_tier]
            missing_3d = [a for a in t3d.missing_artifacts() if not a.id.startswith("unirig_")]
            if missing_3d:
                _log_line(f"\nDownloading 3D tier models ({t3d.label})...", log_file=log_file)
                for art in missing_3d:
                    _download_with_logging(dl, art, "[3D] ", log_file)

        _log_line(
            f"\n[{_timestamp()}] [OK] Setup complete! Launch anytime via start.bat or the Desktop shortcut.",
            log_file=log_file,
        )
        return 0
    except KeyboardInterrupt:
        _log_line(f"\n[{_timestamp()}] [CANCELLED] Setup interrupted by user.", log_file=log_file)
        return 130
    except Exception as exc:
        tb = traceback.format_exc()
        _log_line("\n" + "!" * 64, log_file=log_file)
        _log_line(f"[{_timestamp()}] [ERROR] Setup failed: {exc}", log_file=log_file)
        _log_line(tb.rstrip("\n"), log_file=log_file)
        _log_line("!" * 64, log_file=log_file)
        _log_line(f"Full setup log saved to: {log_file}", log_file=log_file)
        tail = _read_log_tail(log_file, lines=20)
        if tail:
            print("\n--- Last lines of logs/setup.log ---", flush=True)
            for ln in tail:
                print(f"  {ln}", flush=True)
            print("------------------------------------", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
