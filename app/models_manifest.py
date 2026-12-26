"""Verified commercial-safe model catalog (2D Low-to-High & 3D+Rig Low-to-High)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Literal

from .config import MODELS_DIR

TierId = Literal["low", "medium", "high", "ultra"]
RigTierId = Literal["3d_fast", "3d_high", "3d_ultra"]


@dataclass(frozen=True)
class ModelArtifact:
    id: str
    name: str
    repo_id: str
    url: str
    target_subdir: str
    filename: str
    size_bytes: int
    license_name: str
    license_url: str
    commercial_safe: bool
    role: str

    @property
    def local_path(self) -> Path:
        return MODELS_DIR / self.target_subdir / self.filename

    def is_downloaded(self) -> bool:
        p = self.local_path
        return p.exists() and p.is_file() and p.stat().st_size > 1024 * 100

    def to_dict(self) -> dict:
        d = asdict(self)
        d["local_path"] = str(self.local_path)
        d["downloaded"] = self.is_downloaded()
        d["size_gb"] = round(self.size_bytes / (1024 ** 3), 2)
        return d


# Every single artifact below was verified against Hugging Face Hub API (?blobs=true)
# with gated=False and an explicit commercial-permissive license.
# Deliberately EXCLUDED:
#   - stabilityai/sdxl-turbo (non-commercial license)
#   - briaai/RMBG-1.4 / RMBG-2.0 (non-commercial license)
#   - h94/IP-Adapter-FaceID (non-commercial InsightFace/FaceID terms)
#   - depth-anything/Depth-Anything-V2-Base / Large (CC-BY-NC-4.0)
#   - Hunyuan3D (regional exclusion EU/UK/Korea)
#   - Pixal3D (test-only restriction per project policy)

ARTIFACTS: dict[str, ModelArtifact] = {
    "sdxl_vae_fp16_fix": ModelArtifact(
        id="sdxl_vae_fp16_fix",
        name="SDXL VAE FP16 Fix",
        repo_id="madebyollin/sdxl-vae-fp16-fix",
        url="https://huggingface.co/madebyollin/sdxl-vae-fp16-fix/resolve/main/sdxl_vae.safetensors",
        target_subdir="vae",
        filename="sdxl_vae.safetensors",
        size_bytes=334641162,
        license_name="MIT",
        license_url="https://huggingface.co/madebyollin/sdxl-vae-fp16-fix",
        commercial_safe=True,
        role="Shared fp16-safe SDXL VAE",
    ),
    "lowpoly_lora": ModelArtifact(
        id="lowpoly_lora",
        name="Low-Poly Count Slider LoRA (SDXL)",
        repo_id="ntc-ai/SDXL-LoRA-slider.low-poly-count",
        url="https://huggingface.co/ntc-ai/SDXL-LoRA-slider.low-poly-count/resolve/main/low%20poly%20count.safetensors",
        target_subdir="loras",
        filename="low_poly_count.safetensors",
        size_bytes=8789076,
        license_name="MIT",
        license_url="https://huggingface.co/ntc-ai/SDXL-LoRA-slider.low-poly-count",
        commercial_safe=True,
        role="Faceted low-poly style LoRA",
    ),
    "ssd_1b": ModelArtifact(
        id="ssd_1b",
        name="Segmind SSD-1B (Distilled SDXL 1B)",
        repo_id="segmind/SSD-1B",
        url="https://huggingface.co/segmind/SSD-1B/resolve/main/SSD-1B.safetensors",
        target_subdir="checkpoints",
        filename="SSD-1B.safetensors",
        size_bytes=4465671506,
        license_name="Apache-2.0",
        license_url="https://huggingface.co/segmind/SSD-1B",
        commercial_safe=True,
        role="LOW tier fast 4-6GB checkpoint",
    ),
    "sdxl_base": ModelArtifact(
        id="sdxl_base",
        name="Stable Diffusion XL 1.0 Base (FP16)",
        repo_id="stabilityai/stable-diffusion-xl-base-1.0",
        url="https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors",
        target_subdir="checkpoints",
        filename="sd_xl_base_1.0.safetensors",
        size_bytes=6938078334,
        license_name="CreativeML Open RAIL++-M",
        license_url="https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md",
        commercial_safe=True,
        role="Core SDXL 1.0 checkpoint (MEDIUM/HIGH/ULTRA)",
    ),
    "sdxl_lightning_8step_lora": ModelArtifact(
        id="sdxl_lightning_8step_lora",
        name="SDXL-Lightning 8-Step LoRA",
        repo_id="ByteDance/SDXL-Lightning",
        url="https://huggingface.co/ByteDance/SDXL-Lightning/resolve/main/sdxl_lightning_8step_lora.safetensors",
        target_subdir="loras",
        filename="sdxl_lightning_8step_lora.safetensors",
        size_bytes=393854592,
        license_name="CreativeML Open RAIL++-M",
        license_url="https://huggingface.co/ByteDance/SDXL-Lightning/blob/main/LICENSE.md",
        commercial_safe=True,
        role="MEDIUM tier 8-step speed distillation LoRA",
    ),
    "sdxl_refiner": ModelArtifact(
        id="sdxl_refiner",
        name="Stable Diffusion XL 1.0 Refiner",
        repo_id="stabilityai/stable-diffusion-xl-refiner-1.0",
        url="https://huggingface.co/stabilityai/stable-diffusion-xl-refiner-1.0/resolve/main/sd_xl_refiner_1.0.safetensors",
        target_subdir="checkpoints",
        filename="sd_xl_refiner_1.0.safetensors",
        size_bytes=6075981930,
        license_name="CreativeML Open RAIL++-M",
        license_url="https://huggingface.co/stabilityai/stable-diffusion-xl-refiner-1.0",
        commercial_safe=True,
        role="ULTRA tier high-res second-stage refiner",
    ),
    "controlnet_union_sdxl": ModelArtifact(
        id="controlnet_union_sdxl",
        name="ControlNet++ Union SDXL ProMax (Depth/Pose/Canny)",
        repo_id="xinsir/controlnet-union-sdxl-1.0",
        url="https://huggingface.co/xinsir/controlnet-union-sdxl-1.0/resolve/main/diffusion_pytorch_model_promax.safetensors",
        target_subdir="controlnet",
        filename="controlnet_union_sdxl_promax.safetensors",
        size_bytes=2513342408,
        license_name="Apache-2.0",
        license_url="https://huggingface.co/xinsir/controlnet-union-sdxl-1.0",
        commercial_safe=True,
        role="Unified Depth, OpenPose & Canny ControlNet for SDXL",
    ),
    "ipadapter_plus_sdxl": ModelArtifact(
        id="ipadapter_plus_sdxl",
        name="IP-Adapter Plus SDXL (ViT-H)",
        repo_id="h94/IP-Adapter",
        url="https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors",
        target_subdir="ipadapter",
        filename="ip-adapter-plus_sdxl_vit-h.safetensors",
        size_bytes=847517512,
        license_name="Apache-2.0",
        license_url="https://huggingface.co/h94/IP-Adapter",
        commercial_safe=True,
        role="Style reference & character transfer IP-Adapter",
    ),
    "clip_vision_vith": ModelArtifact(
        id="clip_vision_vith",
        name="OpenCLIP ViT-H-14 Image Encoder",
        repo_id="h94/IP-Adapter",
        url="https://huggingface.co/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors",
        target_subdir="clip_vision",
        filename="CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors",
        size_bytes=2528373448,
        license_name="MIT / Apache-2.0",
        license_url="https://huggingface.co/laion/CLIP-ViT-H-14-laion2B-s32B-b79K",
        commercial_safe=True,
        role="CLIP Vision encoder for IP-Adapter Plus SDXL",
    ),
    "birefnet_bg": ModelArtifact(
        id="birefnet_bg",
        name="BiRefNet Background Removal",
        repo_id="Comfy-Org/BiRefNet",
        url="https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors",
        target_subdir="background_removal",
        filename="birefnet.safetensors",
        size_bytes=444473596,
        license_name="MIT",
        license_url="https://huggingface.co/Comfy-Org/BiRefNet",
        commercial_safe=True,
        role="Clean alpha cutout for Transparent PNG & 3D input",
    ),
    "trellis2_turbo_int8": ModelArtifact(
        id="trellis2_turbo_int8",
        name="TRELLIS.2 Turbo (INT8 Quantized)",
        repo_id="voyager-so/TRELLIS.2-Turbo",
        url="https://huggingface.co/voyager-so/TRELLIS.2-Turbo/resolve/main/comfyui/trellis_2_turbo_int8_convrot.safetensors",
        target_subdir="diffusion_models",
        filename="trellis_2_turbo_int8_convrot.safetensors",
        size_bytes=5253048176,
        license_name="MIT",
        license_url="https://huggingface.co/voyager-so/TRELLIS.2-Turbo",
        commercial_safe=True,
        role="Fast 3D image-to-mesh diffusion model (8-12GB VRAM)",
    ),
    "trellis2_int8": ModelArtifact(
        id="trellis2_int8",
        name="TRELLIS.2 4B (INT8 Quantized)",
        repo_id="Comfy-Org/TRELLIS.2",
        url="https://huggingface.co/Comfy-Org/TRELLIS.2/resolve/main/diffusion_models/trellis_2_int8_convrot.safetensors",
        target_subdir="diffusion_models",
        filename="trellis_2_int8_convrot.safetensors",
        size_bytes=5253048192,
        license_name="MIT",
        license_url="https://huggingface.co/Comfy-Org/TRELLIS.2",
        commercial_safe=True,
        role="High-detail 3D image-to-mesh diffusion model (12GB VRAM)",
    ),
    "trellis2_bf16": ModelArtifact(
        id="trellis2_bf16",
        name="TRELLIS.2 4B (Full BF16)",
        repo_id="Comfy-Org/TRELLIS.2",
        url="https://huggingface.co/Comfy-Org/TRELLIS.2/resolve/main/diffusion_models/trellis_2_bf16.safetensors",
        target_subdir="diffusion_models",
        filename="trellis_2_bf16.safetensors",
        size_bytes=10338297616,
        license_name="MIT",
        license_url="https://huggingface.co/Comfy-Org/TRELLIS.2",
        commercial_safe=True,
        role="Ultra 3D image-to-mesh diffusion model (16-24GB VRAM)",
    ),
    "trellis2_shape_vae": ModelArtifact(
        id="trellis2_shape_vae",
        name="TRELLIS.2 Shape VAE (BF16)",
        repo_id="Comfy-Org/TRELLIS.2",
        url="https://huggingface.co/Comfy-Org/TRELLIS.2/resolve/main/vae/trellis_2_shape_vae_bf16.safetensors",
        target_subdir="vae",
        filename="trellis_2_shape_vae_bf16.safetensors",
        size_bytes=1095844024,
        license_name="MIT",
        license_url="https://huggingface.co/Comfy-Org/TRELLIS.2",
        commercial_safe=True,
        role="TRELLIS.2 sparse structure and shape decoder VAE",
    ),
    "trellis2_texture_vae": ModelArtifact(
        id="trellis2_texture_vae",
        name="TRELLIS.2 Texture VAE (BF16)",
        repo_id="Comfy-Org/TRELLIS.2",
        url="https://huggingface.co/Comfy-Org/TRELLIS.2/resolve/main/vae/trellis_2_texture_vae_bf16.safetensors",
        target_subdir="vae",
        filename="trellis_2_texture_vae_bf16.safetensors",
        size_bytes=948461364,
        license_name="MIT",
        license_url="https://huggingface.co/Comfy-Org/TRELLIS.2",
        commercial_safe=True,
        role="TRELLIS.2 PBR voxel texture decoder VAE",
    ),
    "trellis2_dinov3": ModelArtifact(
        id="trellis2_dinov3",
        name="DINOv3 ViT-L/16 Image Encoder",
        repo_id="Comfy-Org/TRELLIS.2",
        url="https://huggingface.co/Comfy-Org/TRELLIS.2/resolve/main/clip_vision/dino_v3_vit_l.safetensors",
        target_subdir="clip_vision",
        filename="dino_v3_vit_l.safetensors",
        size_bytes=1212559776,
        license_name="DINOv3 License (Commercial Permitted w/ Notice)",
        license_url="https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md",
        commercial_safe=True,
        role="TRELLIS.2 conditioning image encoder",
    ),
    "unirig_skeleton": ModelArtifact(
        id="unirig_skeleton",
        name="UniRig Skeleton Predictor",
        repo_id="VAST-AI/UniRig",
        url="https://huggingface.co/VAST-AI/UniRig/resolve/main/skeleton/articulation-xl_quantization_256/model.ckpt",
        target_subdir="unirig",
        filename="unirig_skeleton_articulation_xl.ckpt",
        size_bytes=1439617174,
        license_name="MIT",
        license_url="https://huggingface.co/VAST-AI/UniRig",
        commercial_safe=True,
        role="Neural skeleton prediction for complex characters",
    ),
    "unirig_skin": ModelArtifact(
        id="unirig_skin",
        name="UniRig Skinning Weight Predictor",
        repo_id="VAST-AI/UniRig",
        url="https://huggingface.co/VAST-AI/UniRig/resolve/main/skin/articulation-xl/model.ckpt",
        target_subdir="unirig",
        filename="unirig_skin_articulation_xl.ckpt",
        size_bytes=4375464854,
        license_name="MIT",
        license_url="https://huggingface.co/VAST-AI/UniRig",
        commercial_safe=True,
        role="Neural skin weight prediction",
    ),
}


@dataclass(frozen=True)
class QualityTier2D:
    id: TierId
    label: str
    model_name: str
    vram_min_gb: float
    vram_label: str
    expected_speed: str
    quality_level: str
    resolution: int
    steps: int
    cfg: float
    sampler_name: str
    scheduler: str
    use_refiner: bool
    use_controlnet: bool
    artifact_ids: tuple[str, ...]
    description: str

    def total_size_bytes(self) -> int:
        return sum(ARTIFACTS[aid].size_bytes for aid in self.artifact_ids)

    def missing_artifacts(self) -> list[ModelArtifact]:
        return [ARTIFACTS[aid] for aid in self.artifact_ids if not ARTIFACTS[aid].is_downloaded()]

    def is_installed(self) -> bool:
        return len(self.missing_artifacts()) == 0

    def to_dict(self) -> dict:
        total_b = self.total_size_bytes()
        missing = self.missing_artifacts()
        missing_b = sum(a.size_bytes for a in missing)
        return {
            "id": self.id,
            "label": self.label,
            "model_name": self.model_name,
            "vram_min_gb": self.vram_min_gb,
            "vram_label": self.vram_label,
            "expected_speed": self.expected_speed,
            "quality_level": self.quality_level,
            "resolution": self.resolution,
            "steps": self.steps,
            "cfg": self.cfg,
            "sampler_name": self.sampler_name,
            "scheduler": self.scheduler,
            "use_refiner": self.use_refiner,
            "use_controlnet": self.use_controlnet,
            "description": self.description,
            "total_size_gb": round(total_b / (1024 ** 3), 2),
            "missing_size_gb": round(missing_b / (1024 ** 3), 2),
            "installed": len(missing) == 0,
            "artifacts": [ARTIFACTS[aid].to_dict() for aid in self.artifact_ids],
        }


TIERS_2D: dict[TierId, QualityTier2D] = {
    "low": QualityTier2D(
        id="low",
        label="LOW (4-6 GB VRAM)",
        model_name="Segmind SSD-1B + Low-Poly LoRA",
        vram_min_gb=4.0,
        vram_label="4-6 GB VRAM",
        expected_speed="Fastest (~4-12 sec)",
        quality_level="Good (768px)",
        resolution=768,
        steps=20,
        cfg=7.5,
        sampler_name="euler_ancestral",
        scheduler="normal",
        use_refiner=False,
        use_controlnet=False,
        artifact_ids=("ssd_1b", "sdxl_vae_fp16_fix", "lowpoly_lora", "ipadapter_plus_sdxl", "clip_vision_vith", "birefnet_bg"),
        description="Lightweight distilled SDXL (Apache-2.0). Ideal for 4-6 GB GPUs or fast drafts.",
    ),
    "medium": QualityTier2D(
        id="medium",
        label="MEDIUM (8 GB VRAM)",
        model_name="SDXL 1.0 + 8-Step Lightning + ControlNet",
        vram_min_gb=7.5,
        vram_label="8 GB VRAM",
        expected_speed="Fast (~5-10 sec)",
        quality_level="Balanced (896px)",
        resolution=896,
        steps=8,
        cfg=2.0,
        sampler_name="euler",
        scheduler="sgm_uniform",
        use_refiner=False,
        use_controlnet=True,
        artifact_ids=("sdxl_base", "sdxl_lightning_8step_lora", "sdxl_vae_fp16_fix", "lowpoly_lora", "controlnet_union_sdxl", "ipadapter_plus_sdxl", "clip_vision_vith", "birefnet_bg"),
        description="Balanced speed and crisp low-poly pose adherence for 8 GB GPUs.",
    ),
    "high": QualityTier2D(
        id="high",
        label="HIGH (12 GB VRAM - RTX 3080 Ti)",
        model_name="SDXL 1.0 FP16 + ControlNet ProMax + IP-Adapter",
        vram_min_gb=11.0,
        vram_label="12 GB VRAM",
        expected_speed="Medium (~14-24 sec)",
        quality_level="High (1024px)",
        resolution=1024,
        steps=26,
        cfg=6.5,
        sampler_name="dpmpp_2m",
        scheduler="karras",
        use_refiner=False,
        use_controlnet=True,
        artifact_ids=("sdxl_base", "sdxl_vae_fp16_fix", "lowpoly_lora", "controlnet_union_sdxl", "ipadapter_plus_sdxl", "clip_vision_vith", "birefnet_bg"),
        description="Best full-resolution 1024px quality tailored for NVIDIA RTX 3080 Ti (12 GB VRAM).",
    ),
    "ultra": QualityTier2D(
        id="ultra",
        label="ULTRA (16-24 GB VRAM)",
        model_name="SDXL 1.0 + Refiner + High-Res Pass",
        vram_min_gb=16.0,
        vram_label="16-24 GB VRAM Required",
        expected_speed="Slow (~35-60 sec)",
        quality_level="Maximum (1152px + Refiner)",
        resolution=1152,
        steps=32,
        cfg=6.5,
        sampler_name="dpmpp_2m",
        scheduler="karras",
        use_refiner=True,
        use_controlnet=True,
        artifact_ids=("sdxl_base", "sdxl_refiner", "sdxl_vae_fp16_fix", "lowpoly_lora", "controlnet_union_sdxl", "ipadapter_plus_sdxl", "clip_vision_vith", "birefnet_bg"),
        description="Two-stage Base + Refiner pipeline for 16-24 GB GPUs. Auto-drops to HIGH if 12 GB runs out of VRAM.",
    ),
}


@dataclass(frozen=True)
class QualityTier3D:
    id: RigTierId
    label: str
    model_name: str
    vram_min_gb: float
    vram_label: str
    expected_speed: str
    quality_level: str
    trellis_checkpoint: str
    shape_steps: int
    target_resolution: int
    target_faces: int
    texture_size: int
    rig_method: Literal["geometric_a_pose", "unirig_with_fallback"]
    artifact_ids: tuple[str, ...]
    description: str

    def total_size_bytes(self) -> int:
        return sum(ARTIFACTS[aid].size_bytes for aid in self.artifact_ids)

    def missing_artifacts(self) -> list[ModelArtifact]:
        return [ARTIFACTS[aid] for aid in self.artifact_ids if not ARTIFACTS[aid].is_downloaded()]

    def is_installed(self) -> bool:
        return len(self.missing_artifacts()) == 0

    def to_dict(self) -> dict:
        total_b = self.total_size_bytes()
        missing = self.missing_artifacts()
        missing_b = sum(a.size_bytes for a in missing)
        return {
            "id": self.id,
            "label": self.label,
            "model_name": self.model_name,
            "vram_min_gb": self.vram_min_gb,
            "vram_label": self.vram_label,
            "expected_speed": self.expected_speed,
            "quality_level": self.quality_level,
            "target_resolution": self.target_resolution,
            "target_faces": self.target_faces,
            "texture_size": self.texture_size,
            "rig_method": self.rig_method,
            "description": self.description,
            "total_size_gb": round(total_b / (1024 ** 3), 2),
            "missing_size_gb": round(missing_b / (1024 ** 3), 2),
            "installed": len(missing) == 0,
            "artifacts": [ARTIFACTS[aid].to_dict() for aid in self.artifact_ids],
        }


TIERS_3D: dict[RigTierId, QualityTier3D] = {
    "3d_fast": QualityTier3D(
        id="3d_fast",
        label="FAST / LOW 3D (8-12 GB VRAM)",
        model_name="TRELLIS.2 Turbo INT8 + Mesh2Motion-Style Auto-Rig",
        vram_min_gb=8.0,
        vram_label="8-12 GB VRAM",
        expected_speed="Fast (~45-90 sec)",
        quality_level="Game Low-Poly (6k tris)",
        trellis_checkpoint="trellis_2_turbo_int8_convrot.safetensors",
        shape_steps=4,
        target_resolution=1024,
        target_faces=6000,
        texture_size=1024,
        rig_method="geometric_a_pose",
        artifact_ids=("trellis2_turbo_int8", "trellis2_shape_vae", "trellis2_texture_vae", "trellis2_dinov3", "birefnet_bg"),
        description="4-step distilled TRELLIS.2 INT8 + instant zero-VRAM A-Pose humanoid skeleton & Idle/Walk animation export.",
    ),
    "3d_high": QualityTier3D(
        id="3d_high",
        label="HIGH 3D + UNIRIG (12 GB VRAM - RTX 3080 Ti)",
        model_name="TRELLIS.2 INT8 (1024) + UniRig / A-Pose Rig",
        vram_min_gb=11.0,
        vram_label="12 GB VRAM",
        expected_speed="Medium (~2-4 min)",
        quality_level="Crisp Game Asset (10k tris, 2K tex)",
        trellis_checkpoint="trellis_2_int8_convrot.safetensors",
        shape_steps=12,
        target_resolution=1024,
        target_faces=10000,
        texture_size=2048,
        rig_method="unirig_with_fallback",
        artifact_ids=("trellis2_int8", "trellis2_shape_vae", "trellis2_texture_vae", "trellis2_dinov3", "birefnet_bg", "unirig_skeleton", "unirig_skin"),
        description="Full 12-step TRELLIS.2 INT8 + MIT UniRig neural skinning (falls back safely to A-Pose Auto-Rig if VRAM fills).",
    ),
    "3d_ultra": QualityTier3D(
        id="3d_ultra",
        label="ULTRA 3D + UNIRIG (16-24 GB VRAM)",
        model_name="TRELLIS.2 BF16 (1536 Cascade) + UniRig",
        vram_min_gb=16.0,
        vram_label="16-24 GB VRAM Required",
        expected_speed="Slow (~5-8 min)",
        quality_level="Maximum Detail (14k tris, 2K tex)",
        trellis_checkpoint="trellis_2_bf16.safetensors",
        shape_steps=12,
        target_resolution=1536,
        target_faces=14000,
        texture_size=2048,
        rig_method="unirig_with_fallback",
        artifact_ids=("trellis2_bf16", "trellis2_shape_vae", "trellis2_texture_vae", "trellis2_dinov3", "birefnet_bg", "unirig_skeleton", "unirig_skin"),
        description="Full-precision BF16 1536-voxel cascade. Requires 16-24 GB VRAM; auto-drops to HIGH INT8 on 12 GB cards.",
    ),
}
