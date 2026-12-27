"""Local hardware detection (NVIDIA GPU, VRAM, CUDA, disk) & tier recommendation."""

from __future__ import annotations

import platform
import re
import shutil
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path

from .config import ROOT_DIR
from .models_manifest import RigTierId, TIERS_2D, TIERS_3D, TierId


@dataclass
class HardwareProfile:
    os_name: str
    cpu_count: int
    gpu_name: str
    vram_total_mb: int
    vram_free_mb: int
    has_nvidia_gpu: bool
    cuda_version: str
    driver_version: str
    disk_free_gb: float
    recommended_2d_tier: TierId
    recommended_3d_tier: RigTierId
    comfy_vram_mode: str
    status_message: str

    @property
    def vram_total_gb(self) -> float:
        return round(self.vram_total_mb / 1024.0, 1)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["vram_total_gb"] = self.vram_total_gb
        return d


def recommend_2d_tier(vram_mb: int, has_nvidia: bool) -> TierId:
    if not has_nvidia or vram_mb <= 0:
        return "low"
    if vram_mb >= 15800:
        return "ultra"
    if vram_mb >= 10800:
        # 12 GB RTX 3080 Ti -> HIGH tier
        return "high"
    if vram_mb >= 7200:
        return "medium"
    return "low"


def recommend_3d_tier(vram_mb: int, has_nvidia: bool) -> RigTierId:
    if not has_nvidia or vram_mb <= 0:
        return "3d_fast"
    if vram_mb >= 15800:
        return "3d_ultra"
    if vram_mb >= 10800:
        return "3d_high"
    return "3d_fast"


def recommend_comfy_vram_flag(vram_mb: int, has_nvidia: bool) -> str:
    if not has_nvidia or vram_mb <= 0:
        return "--cpu"
    if vram_mb < 7500:
        return "--lowvram"
    if vram_mb < 15000:
        # On 12 GB cards, normalvram works great for SDXL and auto-offloads cleanly for TRELLIS.2
        return "--normalvram"
    return "--highvram"


def next_fallback_2d_tier(current: TierId) -> TierId | None:
    order: list[TierId] = ["ultra", "high", "medium", "low"]
    if current not in order:
        return None
    idx = order.index(current)
    return order[idx + 1] if idx + 1 < len(order) else None


def next_fallback_3d_tier(current: RigTierId) -> RigTierId | None:
    order: list[RigTierId] = ["3d_ultra", "3d_high", "3d_fast"]
    if current not in order:
        return None
    idx = order.index(current)
    return order[idx + 1] if idx + 1 < len(order) else None


def _probe_nvidia_smi() -> tuple[str, int, int, str, str] | None:
    smi = shutil.which("nvidia-smi")
    if not smi and platform.system() == "Windows":
        candidates = [
            Path(r"C:\Windows\System32\nvidia-smi.exe"),
            Path(r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"),
        ]
        for cand in candidates:
            if cand.exists():
                smi = str(cand)
                break
    if not smi:
        return None

    try:
        out = subprocess.check_output(
            [
                smi,
                "--query-gpu=name,memory.total,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.STDOUT,
            text=True,
            timeout=5,
        )
        first_line = out.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        name = parts[0]
        total_mb = int(float(parts[1]))
        free_mb = int(float(parts[2]))
        driver = parts[3] if len(parts) > 3 else ""

        cuda_ver = ""
        try:
            full_out = subprocess.check_output([smi], stderr=subprocess.STDOUT, text=True, timeout=5)
            m = re.search(r"CUDA Version:\s*([0-9]+\.[0-9]+)", full_out)
            if m:
                cuda_ver = m.group(1)
        except Exception:
            pass
        return name, total_mb, free_mb, driver, cuda_ver
    except Exception:
        return None


def _probe_torch_cuda() -> tuple[str, int, int, str] | None:
    try:
        import torch  # type: ignore

        if not torch.cuda.is_available():
            return None
        idx = 0
        props = torch.cuda.get_device_properties(idx)
        total_mb = int(props.total_memory // (1024 * 1024))
        free_b, _ = torch.cuda.mem_get_info(idx)
        free_mb = int(free_b // (1024 * 1024))
        cuda_ver = getattr(torch.version, "cuda", "") or ""
        return props.name, total_mb, free_mb, str(cuda_ver)
    except Exception:
        return None


def _probe_windows_wmi() -> tuple[str, int] | None:
    if platform.system() != "Windows":
        return None
    try:
        ps = [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json",
        ]
        out = subprocess.check_output(ps, stderr=subprocess.STDOUT, text=True, timeout=6)
        import json

        data = json.loads(out)
        if isinstance(data, dict):
            data = [data]
        for gpu in data:
            name = str(gpu.get("Name", ""))
            if "nvidia" in name.lower():
                ram_bytes = int(gpu.get("AdapterRAM") or 0)
                # Note: WMI AdapterRAM caps at 4 GB on some systems, so only use as fallback hint
                mb = max(0, ram_bytes // (1024 * 1024))
                if "3080 ti" in name.lower() and mb <= 4096:
                    mb = 12288
                return name, mb
    except Exception:
        pass
    return None


def detect_hardware(path_for_disk: Path = ROOT_DIR) -> HardwareProfile:
    import os

    os_name = f"{platform.system()} {platform.release()}".strip()
    cpu_count = os.cpu_count() or 4
    disk_usage = shutil.disk_usage(path_for_disk)
    disk_free_gb = round(disk_usage.free / (1024 ** 3), 1)

    smi_info = _probe_nvidia_smi()
    if smi_info:
        name, total_mb, free_mb, driver, cuda_ver = smi_info
        has_gpu = True
        rec_2d = recommend_2d_tier(total_mb, True)
        rec_3d = recommend_3d_tier(total_mb, True)
        vram_mode = recommend_comfy_vram_flag(total_mb, True)
        tier_label = TIERS_2D[rec_2d].label
        msg = f"Detected {name} ({round(total_mb/1024, 1)} GB VRAM) -> Auto-selected {tier_label}."
        return HardwareProfile(
            os_name=os_name,
            cpu_count=cpu_count,
            gpu_name=name,
            vram_total_mb=total_mb,
            vram_free_mb=free_mb,
            has_nvidia_gpu=has_gpu,
            cuda_version=cuda_ver or "12.x",
            driver_version=driver,
            disk_free_gb=disk_free_gb,
            recommended_2d_tier=rec_2d,
            recommended_3d_tier=rec_3d,
            comfy_vram_mode=vram_mode,
            status_message=msg,
        )

    torch_info = _probe_torch_cuda()
    if torch_info:
        name, total_mb, free_mb, cuda_ver = torch_info
        rec_2d = recommend_2d_tier(total_mb, True)
        rec_3d = recommend_3d_tier(total_mb, True)
        vram_mode = recommend_comfy_vram_flag(total_mb, True)
        return HardwareProfile(
            os_name=os_name,
            cpu_count=cpu_count,
            gpu_name=name,
            vram_total_mb=total_mb,
            vram_free_mb=free_mb,
            has_nvidia_gpu=True,
            cuda_version=cuda_ver,
            driver_version="",
            disk_free_gb=disk_free_gb,
            recommended_2d_tier=rec_2d,
            recommended_3d_tier=rec_3d,
            comfy_vram_mode=vram_mode,
            status_message=f"Detected {name} ({round(total_mb/1024, 1)} GB VRAM) via CUDA -> Auto-selected {TIERS_2D[rec_2d].label}.",
        )

    wmi_info = _probe_windows_wmi()
    if wmi_info:
        name, total_mb = wmi_info
        rec_2d = recommend_2d_tier(total_mb, True)
        rec_3d = recommend_3d_tier(total_mb, True)
        return HardwareProfile(
            os_name=os_name,
            cpu_count=cpu_count,
            gpu_name=name,
            vram_total_mb=total_mb,
            vram_free_mb=total_mb,
            has_nvidia_gpu=True,
            cuda_version="",
            driver_version="",
            disk_free_gb=disk_free_gb,
            recommended_2d_tier=rec_2d,
            recommended_3d_tier=rec_3d,
            comfy_vram_mode=recommend_comfy_vram_flag(total_mb, True),
            status_message=f"Detected {name} via Windows WMI. Install NVIDIA CUDA drivers for best speed.",
        )

    return HardwareProfile(
        os_name=os_name,
        cpu_count=cpu_count,
        gpu_name="No NVIDIA GPU detected (CPU / Preview Mode)",
        vram_total_mb=0,
        vram_free_mb=0,
        has_nvidia_gpu=False,
        cuda_version="None",
        driver_version="",
        disk_free_gb=disk_free_gb,
        recommended_2d_tier="low",
        recommended_3d_tier="3d_fast",
        comfy_vram_mode="--cpu",
        status_message=(
            "No NVIDIA GPU detected on this machine. UI, 3D viewer, and rigging tools work, "
            "while AI image/mesh generation requires a local NVIDIA GPU (RTX 3080 Ti recommended)."
        ),
    )


def format_oom_message(failed_tier: str, next_tier: str | None) -> str:
    if next_tier:
        return (
            f"GPU memory full on '{failed_tier}' — automatically lowering quality to '{next_tier}' "
            f"and retrying at a smaller size..."
        )
    return (
        "GPU memory full even at the lowest setting. Try closing other GPU apps (games/browsers) "
        "or lowering output resolution in Settings."
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Hardware detection helper")
    parser.add_argument("--vram-flag", action="store_true", help="Print only the ComfyUI VRAM flag")
    args = parser.parse_args()
    profile = detect_hardware()
    if args.vram_flag:
        print(profile.comfy_vram_mode)
    else:
        import json

        print(json.dumps(profile.to_dict(), indent=2))

