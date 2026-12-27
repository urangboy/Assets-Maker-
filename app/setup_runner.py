"""Installer helper run by setup.bat / Install-and-Run.bat to install ComfyUI, nodes, model paths, and tiers."""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from .config import COMFY_DIR, MODELS_DIR, ROOT_DIR, RUNTIME_DIR, ensure_runtime_dirs
from .downloader import ModelDownloader
from .hardware import detect_hardware
from .models_manifest import ARTIFACTS, TIERS_2D, TIERS_3D


CUSTOM_NODES = [
    ("ComfyUI_IPAdapter_plus", "https://github.com/cubiq/ComfyUI_IPAdapter_plus.git"),
    ("comfyui_controlnet_aux", "https://github.com/Fannovel16/comfyui_controlnet_aux.git"),
]


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    print(f"[setup] Running: {' '.join(cmd)}")
    subprocess.check_call(cmd, cwd=str(cwd) if cwd else None)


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


def install_comfyui(skip_pip: bool = False) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if not (COMFY_DIR / "main.py").exists():
        _run(["git", "clone", "--depth", "1", "https://github.com/Comfy-Org/ComfyUI.git", str(COMFY_DIR)])
    else:
        print("[setup] ComfyUI already cloned; skipping clone.")

    req = COMFY_DIR / "requirements.txt"
    if not skip_pip and req.exists():
        _run([sys.executable, "-m", "pip", "install", "--upgrade", "-r", str(req)])

    nodes_dir = COMFY_DIR / "custom_nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    for name, url in CUSTOM_NODES:
        dest = nodes_dir / name
        if not dest.exists():
            _run(["git", "clone", "--depth", "1", url, str(dest)])
        node_req = dest / "requirements.txt"
        if not skip_pip and node_req.exists():
            _run([sys.executable, "-m", "pip", "install", "-r", str(node_req)])

    write_extra_model_paths_yaml()


def create_windows_desktop_shortcut() -> None:
    if platform.system() != "Windows":
        return
    try:
        start_bat = str((ROOT_DIR / "start.bat").resolve())
        workdir = str(ROOT_DIR.resolve())
        ps_cmd = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desktop = [Environment]::GetFolderPath('Desktop'); "
            "$sc = $ws.CreateShortcut((Join-Path $desktop 'LowPoly Character Creator.lnk')); "
            f"$sc.TargetPath = '{start_bat}'; "
            f"$sc.WorkingDirectory = '{workdir}'; "
            "$sc.Description = 'Launch LowPoly Character Creator (Local GPU Studio)'; "
            "$sc.Save()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
        print("[setup] Desktop shortcut created: LowPoly Character Creator.lnk")
    except Exception as exc:
        print(f"[setup] Warning: Could not create desktop shortcut: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="LowPoly Character Creator Local Setup")
    parser.add_argument("--auto", action="store_true", help="Non-interactive one-click setup")
    parser.add_argument("--tier", choices=list(TIERS_2D.keys()), default=None, help="2D quality tier to download")
    parser.add_argument("--with-3d", action="store_true", help="Also download recommended Phase 2 3D+Rig models")
    parser.add_argument("--no-shortcut", action="store_true", help="Skip desktop shortcut creation")
    parser.add_argument("--dry-run", action="store_true", help="Only inspect hardware and plan downloads")
    args = parser.parse_args()

    ensure_runtime_dirs()
    hw = detect_hardware()
    print("=" * 64)
    print("  LowPoly Character Creator - Local PC Installer")
    print("=" * 64)
    print(f"  OS:        {hw.os_name}")
    print(f"  GPU:       {hw.gpu_name}")
    print(f"  VRAM:      {hw.vram_total_gb} GB")
    print(f"  Free Disk: {hw.disk_free_gb} GB")
    print(f"  Auto Tier: {TIERS_2D[hw.recommended_2d_tier].label}")
    print("=" * 64)

    chosen_tier = args.tier or hw.recommended_2d_tier
    t2d = TIERS_2D[chosen_tier]
    missing_2d = t2d.missing_artifacts()
    total_gb = round(sum(a.size_bytes for a in missing_2d) / (1024 ** 3), 2)

    if args.dry_run:
        write_extra_model_paths_yaml()
        print(f"[dry-run] Selected tier={chosen_tier}, missing={len(missing_2d)} files ({total_gb} GB).")
        return 0

    install_comfyui()

    if not args.no_shortcut:
        create_windows_desktop_shortcut()

    print(f"\nSelected 2D Tier: {t2d.label} ({t2d.model_name})")
    print(f"Files to download: {len(missing_2d)} (~{total_gb} GB total)")

    if not args.auto and missing_2d:
        ans = input(f"Download {total_gb} GB now? [Y/n]: ").strip().lower()
        if ans == "n":
            print("Skipped model download for now. You can download inside the app UI anytime.")
            return 0

    dl = ModelDownloader()
    if missing_2d:
        print("\nDownloading models (resume-supported if interrupted)...")
        for art in missing_2d:
            print(f" -> {art.name} ({round(art.size_bytes / (1024**3), 2)} GB) [{art.license_name}]")
            dl.download_single_artifact(
                art,
                on_chunk=lambda done, tot: print(
                    f"\r    Progress: {min(100.0, done * 100.0 / max(1, tot)):5.1f}% ({done // (1024*1024)}/{tot // (1024*1024)} MB)",
                    end="",
                    flush=True,
                ),
            )
            print()

    if args.with_3d:
        t3d = TIERS_3D[hw.recommended_3d_tier]
        missing_3d = [a for a in t3d.missing_artifacts() if not a.id.startswith("unirig_")]
        for art in missing_3d:
            print(f" -> [3D] {art.name} ({round(art.size_bytes / (1024**3), 2)} GB)")
            dl.download_single_artifact(art)

    print("\nSetup complete! Launch anytime via start.bat or the Desktop shortcut.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
