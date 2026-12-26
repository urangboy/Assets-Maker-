"""ComfyUI API workflow builders for 2D Low-Poly, Turnaround, Cutout, and 3D TRELLIS.2."""

from __future__ import annotations

import copy
from typing import Any

from .config import build_character_prompt
from .models_manifest import ARTIFACTS, TIERS_2D, TIERS_3D, RigTierId, TierId


def _load_2d_checkpoint_nodes(
    prompt: dict[str, Any],
    tier_id: TierId,
    use_lightning: bool = False,
) -> tuple[str, str, str]:
    """Attach Checkpoint + VAE + Low-Poly LoRA (and optional Lightning LoRA). Returns (model_node, clip_node, vae_node)."""
    tier = TIERS_2D[tier_id]
    ckpt_name = (
        ARTIFACTS["ssd_1b"].filename if tier_id == "low" else ARTIFACTS["sdxl_base"].filename
    )

    prompt["1"] = {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": ckpt_name},
    }
    prompt["2"] = {
        "class_type": "VAELoader",
        "inputs": {"vae_name": ARTIFACTS["sdxl_vae_fp16_fix"].filename},
    }

    # Apply MIT Low-Poly Slider LoRA
    prompt["3"] = {
        "class_type": "LoraLoader",
        "inputs": {
            "model": ["1", 0],
            "clip": ["1", 1],
            "lora_name": ARTIFACTS["lowpoly_lora"].filename,
            "strength_model": 0.85,
            "strength_clip": 0.85,
        },
    }
    model_ref, clip_ref = "3", "3"

    if tier_id == "medium" or use_lightning:
        prompt["4"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "model": [model_ref, 0],
                "clip": [clip_ref, 1],
                "lora_name": ARTIFACTS["sdxl_lightning_8step_lora"].filename,
                "strength_model": 1.0,
                "strength_clip": 1.0,
            },
        }
        model_ref, clip_ref = "4", "4"

    return model_ref, clip_ref, "2"


def _attach_style_ipadapter(
    prompt: dict[str, Any],
    next_id: int,
    model_ref: str,
    style_image_name: str,
    style_strength: float,
    weight_type: str = "style transfer",
) -> tuple[str, int]:
    """Attach IP-Adapter Plus SDXL (Apache-2.0) in style-only mode (never copies face/outfit)."""
    ipa_load_id = str(next_id)
    clip_load_id = str(next_id + 1)
    img_load_id = str(next_id + 2)
    ipa_apply_id = str(next_id + 3)

    prompt[ipa_load_id] = {
        "class_type": "IPAdapterModelLoader",
        "inputs": {"ipadapter_file": ARTIFACTS["ipadapter_plus_sdxl"].filename},
    }
    prompt[clip_load_id] = {
        "class_type": "CLIPVisionLoader",
        "inputs": {"clip_name": ARTIFACTS["clip_vision_vith"].filename},
    }
    prompt[img_load_id] = {
        "class_type": "LoadImage",
        "inputs": {"image": style_image_name},
    }
    prompt[ipa_apply_id] = {
        "class_type": "IPAdapterAdvanced",
        "inputs": {
            "model": [model_ref, 0],
            "ipadapter": [ipa_load_id, 0],
            "clip_vision": [clip_load_id, 0],
            "image": [img_load_id, 0],
            "weight": round(max(0.0, min(1.2, style_strength)), 3),
            "weight_type": weight_type,
            "combine_embeds": "concat",
            "start_at": 0.0,
            "end_at": 1.0,
            "embeds_scaling": "V only",
        },
    }
    return ipa_apply_id, next_id + 4


def _attach_birefnet_cutout(
    prompt: dict[str, Any],
    next_id: int,
    image_ref: tuple[str, int],
    filename_prefix: str,
) -> int:
    bg_load_id = str(next_id)
    rm_bg_id = str(next_id + 1)
    inv_id = str(next_id + 2)
    join_id = str(next_id + 3)
    save_id = str(next_id + 4)

    prompt[bg_load_id] = {
        "class_type": "LoadBackgroundRemovalModel",
        "inputs": {"bg_removal_name": ARTIFACTS["birefnet_bg"].filename},
    }
    prompt[rm_bg_id] = {
        "class_type": "RemoveBackground",
        "inputs": {
            "bg_removal_model": [bg_load_id, 0],
            "image": list(image_ref),
            "resolution": 1024,
        },
    }
    prompt[inv_id] = {
        "class_type": "InvertMask",
        "inputs": {"mask": [rm_bg_id, 0]},
    }
    prompt[join_id] = {
        "class_type": "JoinImageWithAlpha",
        "inputs": {
            "image": list(image_ref),
            "alpha": [inv_id, 0],
        },
    }
    prompt[save_id] = {
        "class_type": "SaveImage",
        "inputs": {
            "images": [join_id, 0],
            "filename_prefix": filename_prefix,
        },
    }
    return next_id + 5


def build_text_to_lowpoly_workflow(
    prompt_text: str,
    tier_id: TierId = "high",
    seed: int = 42,
    style_strength: float = 0.75,
    style_image_name: str | None = None,
    pose_image_name: str | None = None,
    hair_style: str = "keep",
    hair_color: str = "",
    skin_color: str = "",
    outfit_color: str = "",
    horns: bool = False,
    tail: bool = False,
    species_lower: str = "human",
    transparent_bg: bool = False,
    view_angle: str = "front",
    width: int | None = None,
    height: int | None = None,
    filename_prefix: str = "lpcc/text_lowpoly",
) -> dict[str, Any]:
    """Build ComfyUI API graph for Text-to-LowPoly character creation."""
    tier = TIERS_2D[tier_id]
    pos_text, neg_text = build_character_prompt(
        prompt_text,
        hair_style=hair_style,
        hair_color=hair_color,
        skin_color=skin_color,
        outfit_color=outfit_color,
        horns=horns,
        tail=tail,
        species_lower=species_lower,
        view_angle=view_angle,
    )
    w = width or tier.resolution
    h = height or tier.resolution

    wf: dict[str, Any] = {}
    model_ref, clip_ref, vae_ref = _load_2d_checkpoint_nodes(wf, tier_id)
    nid = 10

    # Low-Poly LoRA strength scales subtly with Style Strength slider (0.45 .. 1.15)
    wf["3"]["inputs"]["strength_model"] = round(0.45 + 0.70 * style_strength, 2)
    wf["3"]["inputs"]["strength_clip"] = round(0.45 + 0.70 * style_strength, 2)

    if style_image_name:
        model_ref, nid = _attach_style_ipadapter(
            wf,
            nid,
            model_ref,
            style_image_name=style_image_name,
            style_strength=max(0.25, style_strength),
            weight_type="style transfer",
        )

    wf[str(nid)] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": pos_text, "clip": [clip_ref, 1 if clip_ref != "1" else 1]},
    }
    pos_id = str(nid)
    nid += 1

    wf[str(nid)] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": neg_text, "clip": [clip_ref, 1 if clip_ref != "1" else 1]},
    }
    neg_id = str(nid)
    nid += 1

    # Optional A-Pose OpenPose ControlNet guidance for crisp full-body A-pose
    if pose_image_name and tier.use_controlnet and species_lower == "human":
        cn_load = str(nid)
        cn_type = str(nid + 1)
        pose_img = str(nid + 2)
        cn_apply = str(nid + 3)
        wf[cn_load] = {
            "class_type": "ControlNetLoader",
            "inputs": {"control_net_name": ARTIFACTS["controlnet_union_sdxl"].filename},
        }
        wf[cn_type] = {
            "class_type": "SetUnionControlNetType",
            "inputs": {"control_net": [cn_load, 0], "type": "openpose"},
        }
        wf[pose_img] = {
            "class_type": "LoadImage",
            "inputs": {"image": pose_image_name},
        }
        wf[cn_apply] = {
            "class_type": "ControlNetApplyAdvanced",
            "inputs": {
                "positive": [pos_id, 0],
                "negative": [neg_id, 0],
                "control_net": [cn_type, 0],
                "image": [pose_img, 0],
                "strength": 0.65,
                "start_percent": 0.0,
                "end_percent": 0.75,
                "vae": [vae_ref, 0],
            },
        }
        pos_cond_ref = [cn_apply, 0]
        neg_cond_ref = [cn_apply, 1]
        nid += 4
    else:
        pos_cond_ref = [pos_id, 0]
        neg_cond_ref = [neg_id, 0]

    latent_id = str(nid)
    wf[latent_id] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": w, "height": h, "batch_size": 1},
    }
    nid += 1

    sampler_id = str(nid)
    if tier.use_refiner:
        # Base pass stops at 80%, Refiner polishes final 20%
        total_steps = tier.steps
        switch_step = int(total_steps * 0.8)
        wf[sampler_id] = {
            "class_type": "KSamplerAdvanced",
            "inputs": {
                "model": [model_ref, 0],
                "add_noise": "enable",
                "noise_seed": int(seed),
                "steps": total_steps,
                "cfg": tier.cfg,
                "sampler_name": tier.sampler_name,
                "scheduler": tier.scheduler,
                "positive": pos_cond_ref,
                "negative": neg_cond_ref,
                "latent_image": [latent_id, 0],
                "start_at_step": 0,
                "end_at_step": switch_step,
                "return_with_leftover_noise": "enable",
            },
        }
        ref_ckpt = str(nid + 1)
        ref_pos = str(nid + 2)
        ref_neg = str(nid + 3)
        ref_sampler = str(nid + 4)
        wf[ref_ckpt] = {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": ARTIFACTS["sdxl_refiner"].filename},
        }
        wf[ref_pos] = {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": pos_text, "clip": [ref_ckpt, 1]},
        }
        wf[ref_neg] = {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": neg_text, "clip": [ref_ckpt, 1]},
        }
        wf[ref_sampler] = {
            "class_type": "KSamplerAdvanced",
            "inputs": {
                "model": [ref_ckpt, 0],
                "add_noise": "disable",
                "noise_seed": int(seed),
                "steps": total_steps,
                "cfg": tier.cfg,
                "sampler_name": tier.sampler_name,
                "scheduler": tier.scheduler,
                "positive": [ref_pos, 0],
                "negative": [ref_neg, 0],
                "latent_image": [sampler_id, 0],
                "start_at_step": switch_step,
                "end_at_step": total_steps,
                "return_with_leftover_noise": "disable",
            },
        }
        decode_src = ref_sampler
        nid += 5
    else:
        wf[sampler_id] = {
            "class_type": "KSampler",
            "inputs": {
                "model": [model_ref, 0],
                "seed": int(seed),
                "steps": tier.steps,
                "cfg": tier.cfg,
                "sampler_name": tier.sampler_name,
                "scheduler": tier.scheduler,
                "positive": pos_cond_ref,
                "negative": neg_cond_ref,
                "latent_image": [latent_id, 0],
                "denoise": 1.0,
            },
        }
        decode_src = sampler_id
        nid += 1

    decode_id = str(nid)
    wf[decode_id] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": [decode_src, 0], "vae": [vae_ref, 0]},
    }
    nid += 1

    save_id = str(nid)
    wf[save_id] = {
        "class_type": "SaveImage",
        "inputs": {"images": [decode_id, 0], "filename_prefix": filename_prefix},
    }
    nid += 1

    if transparent_bg:
        _attach_birefnet_cutout(wf, nid, (decode_id, 0), f"{filename_prefix}_alpha")

    return wf


def build_image_to_lowpoly_workflow(
    input_image_name: str,
    prompt_text: str = "",
    tier_id: TierId = "high",
    seed: int = 42,
    style_strength: float = 0.78,
    keep_original: float = 0.65,
    style_image_name: str | None = None,
    hair_style: str = "keep",
    hair_color: str = "",
    skin_color: str = "",
    outfit_color: str = "",
    horns: bool = False,
    tail: bool = False,
    species_lower: str = "human",
    transparent_bg: bool = False,
    view_angle: str = "front",
    filename_prefix: str = "lpcc/img_lowpoly",
) -> dict[str, Any]:
    """Build ComfyUI API graph converting a realistic photo/render into locked low-poly A-pose."""
    tier = TIERS_2D[tier_id]
    res = tier.resolution
    char_desc = prompt_text.strip() or "same character outfit, hairstyle, silhouette, and proportions as reference"
    pos_text, neg_text = build_character_prompt(
        char_desc,
        hair_style=hair_style,
        hair_color=hair_color,
        skin_color=skin_color,
        outfit_color=outfit_color,
        horns=horns,
        tail=tail,
        species_lower=species_lower,
        view_angle=view_angle,
    )

    wf: dict[str, Any] = {}
    model_ref, clip_ref, vae_ref = _load_2d_checkpoint_nodes(wf, tier_id)
    wf["3"]["inputs"]["strength_model"] = round(0.55 + 0.65 * style_strength, 2)
    wf["3"]["inputs"]["strength_clip"] = round(0.55 + 0.65 * style_strength, 2)

    nid = 10
    src_img_id = str(nid)
    wf[src_img_id] = {"class_type": "LoadImage", "inputs": {"image": input_image_name}}
    nid += 1

    # Resize input cleanly to target SDXL canvas while preserving aspect ratio via Scale/Crop
    scale_id = str(nid)
    wf[scale_id] = {
        "class_type": "ImageScale",
        "inputs": {
            "image": [src_img_id, 0],
            "upscale_method": "lanczos",
            "width": res,
            "height": res,
            "crop": "center",
        },
    }
    nid += 1

    # Character identity / outfit / colors via Apache-2.0 IP-Adapter Plus SDXL
    ipa_load_id = str(nid)
    clip_load_id = str(nid + 1)
    ipa_char_id = str(nid + 2)
    wf[ipa_load_id] = {
        "class_type": "IPAdapterModelLoader",
        "inputs": {"ipadapter_file": ARTIFACTS["ipadapter_plus_sdxl"].filename},
    }
    wf[clip_load_id] = {
        "class_type": "CLIPVisionLoader",
        "inputs": {"clip_name": ARTIFACTS["clip_vision_vith"].filename},
    }
    char_ip_weight = round(0.25 + 0.60 * keep_original, 3)
    wf[ipa_char_id] = {
        "class_type": "IPAdapterAdvanced",
        "inputs": {
            "model": [model_ref, 0],
            "ipadapter": [ipa_load_id, 0],
            "clip_vision": [clip_load_id, 0],
            "image": [scale_id, 0],
            "weight": char_ip_weight,
            "weight_type": "composition" if style_image_name else "linear",
            "combine_embeds": "concat",
            "start_at": 0.0,
            "end_at": 0.85,
            "embeds_scaling": "V only",
        },
    }
    model_ref = ipa_char_id
    nid += 3

    # Optional separate Style Reference (strictly style-transfer only: facets, colours, shading)
    if style_image_name:
        style_img_id = str(nid)
        ipa_style_id = str(nid + 1)
        wf[style_img_id] = {"class_type": "LoadImage", "inputs": {"image": style_image_name}}
        wf[ipa_style_id] = {
            "class_type": "IPAdapterAdvanced",
            "inputs": {
                "model": [model_ref, 0],
                "ipadapter": [ipa_load_id, 0],
                "clip_vision": [clip_load_id, 0],
                "image": [style_img_id, 0],
                "weight": round(0.35 + 0.75 * style_strength, 3),
                "weight_type": "style transfer",
                "combine_embeds": "concat",
                "start_at": 0.0,
                "end_at": 1.0,
                "embeds_scaling": "V only",
            },
        }
        model_ref = ipa_style_id
        nid += 2

    pos_id = str(nid)
    neg_id = str(nid + 1)
    wf[pos_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos_text, "clip": [clip_ref, 1]}}
    wf[neg_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg_text, "clip": [clip_ref, 1]}}
    pos_cond_ref = [pos_id, 0]
    neg_cond_ref = [neg_id, 0]
    nid += 2

    # ControlNet Union Depth + DWPose (Apache-2.0) when tier supports ControlNet
    if tier.use_controlnet:
        cn_load = str(nid)
        depth_prep = str(nid + 1)
        cn_depth_type = str(nid + 2)
        cn_depth_apply = str(nid + 3)

        wf[cn_load] = {
            "class_type": "ControlNetLoader",
            "inputs": {"control_net_name": ARTIFACTS["controlnet_union_sdxl"].filename},
        }
        # Depth-Anything-V2-Small is Apache-2.0 commercial-safe
        wf[depth_prep] = {
            "class_type": "DepthAnythingV2Preprocessor",
            "inputs": {
                "image": [scale_id, 0],
                "ckpt_name": "depth_anything_v2_vits.pth",
                "resolution": res,
            },
        }
        wf[cn_depth_type] = {
            "class_type": "SetUnionControlNetType",
            "inputs": {"control_net": [cn_load, 0], "type": "depth"},
        }
        # When morphing lower body to non-human species (centaur/goat), soften depth control so legs can transform
        depth_str = round((0.25 if species_lower != "human" else 0.35) + 0.45 * keep_original, 3)
        wf[cn_depth_apply] = {
            "class_type": "ControlNetApplyAdvanced",
            "inputs": {
                "positive": pos_cond_ref,
                "negative": neg_cond_ref,
                "control_net": [cn_depth_type, 0],
                "image": [depth_prep, 0],
                "strength": depth_str,
                "start_percent": 0.0,
                "end_percent": 0.72,
                "vae": [vae_ref, 0],
            },
        }
        pos_cond_ref = [cn_depth_apply, 0]
        neg_cond_ref = [cn_depth_apply, 1]
        nid += 4

        if species_lower == "human":
            pose_prep = str(nid)
            cn_pose_type = str(nid + 1)
            cn_pose_apply = str(nid + 2)
            wf[pose_prep] = {
                "class_type": "DWPreprocessor",
                "inputs": {
                    "image": [scale_id, 0],
                    "detect_hand": "enable",
                    "detect_body": "enable",
                    "detect_face": "disable",
                    "resolution": res,
                },
            }
            wf[cn_pose_type] = {
                "class_type": "SetUnionControlNetType",
                "inputs": {"control_net": [cn_load, 0], "type": "openpose"},
            }
            wf[cn_pose_apply] = {
                "class_type": "ControlNetApplyAdvanced",
                "inputs": {
                    "positive": pos_cond_ref,
                    "negative": neg_cond_ref,
                    "control_net": [cn_pose_type, 0],
                    "image": [pose_prep, 0],
                    "strength": round(0.35 + 0.40 * keep_original, 3),
                    "start_percent": 0.0,
                    "end_percent": 0.78,
                    "vae": [vae_ref, 0],
                },
            }
            pos_cond_ref = [cn_pose_apply, 0]
            neg_cond_ref = [cn_pose_apply, 1]
            nid += 3

    # Img2Img Latent Encode — denoise calibrated so low-poly flat shading always overrides photo texture
    vae_enc = str(nid)
    wf[vae_enc] = {
        "class_type": "VAEEncode",
        "inputs": {"pixels": [scale_id, 0], "vae": [vae_ref, 0]},
    }
    nid += 1

    # keep_original 0..1 -> denoise 0.92..0.48
    denoise = round(max(0.45, min(0.95, 0.92 - 0.44 * keep_original)), 3)
    sampler_id = str(nid)
    wf[sampler_id] = {
        "class_type": "KSampler",
        "inputs": {
            "model": [model_ref, 0],
            "seed": int(seed),
            "steps": tier.steps,
            "cfg": tier.cfg,
            "sampler_name": tier.sampler_name,
            "scheduler": tier.scheduler,
            "positive": pos_cond_ref,
            "negative": neg_cond_ref,
            "latent_image": [vae_enc, 0],
            "denoise": denoise,
        },
    }
    nid += 1

    decode_id = str(nid)
    wf[decode_id] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": [sampler_id, 0], "vae": [vae_ref, 0]},
    }
    nid += 1

    save_id = str(nid)
    wf[save_id] = {
        "class_type": "SaveImage",
        "inputs": {"images": [decode_id, 0], "filename_prefix": filename_prefix},
    }
    nid += 1

    if transparent_bg:
        _attach_birefnet_cutout(wf, nid, (decode_id, 0), f"{filename_prefix}_alpha")

    return wf


def build_turnaround_workflow(
    character_image_name: str,
    prompt_text: str,
    tier_id: TierId = "high",
    seed: int = 42,
    view_angle: str = "turnaround",
    pose_sheet_image_name: str | None = None,
    hair_style: str = "keep",
    hair_color: str = "",
    skin_color: str = "",
    outfit_color: str = "",
    horns: bool = False,
    tail: bool = False,
    species_lower: str = "human",
    transparent_bg: bool = False,
    filename_prefix: str = "lpcc/turnaround",
) -> dict[str, Any]:
    """Generate a 3-view Front / Side / Back turnaround sheet (or individual angle) locked to the character."""
    tier = TIERS_2D[tier_id]
    if view_angle == "turnaround":
        # Wide 3-panel canvas divisible by 64 for SDXL
        w = 1344 if tier.resolution >= 1024 else 1152
        h = 768 if tier.resolution >= 1024 else 640
    else:
        w = tier.resolution
        h = tier.resolution

    wf = build_text_to_lowpoly_workflow(
        prompt_text=prompt_text,
        tier_id=tier_id,
        seed=seed,
        style_strength=0.82,
        style_image_name=character_image_name,
        pose_image_name=pose_sheet_image_name,
        hair_style=hair_style,
        hair_color=hair_color,
        skin_color=skin_color,
        outfit_color=outfit_color,
        horns=horns,
        tail=tail,
        species_lower=species_lower,
        transparent_bg=transparent_bg,
        view_angle=view_angle,
        width=w,
        height=h,
        filename_prefix=filename_prefix,
    )

    # For character turnaround consistency, switch the IP-Adapter node from style-only to linear identity+colors
    for node in wf.values():
        if node.get("class_type") == "IPAdapterAdvanced":
            node["inputs"]["weight_type"] = "linear"
            node["inputs"]["weight"] = 0.72
            node["inputs"]["end_at"] = 0.90

    return copy.deepcopy(wf)


def build_transparent_png_workflow(
    image_name: str,
    filename_prefix: str = "lpcc/cutout",
) -> dict[str, Any]:
    """Standalone MIT BiRefNet background removal workflow for any PNG."""
    wf: dict[str, Any] = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
    }
    _attach_birefnet_cutout(wf, 2, ("1", 0), filename_prefix)
    return wf


def build_trellis2_3d_workflow(
    image_name: str,
    tier_3d_id: RigTierId = "3d_high",
    seed: int = 42,
    filename_prefix: str = "lpcc/3d_char",
) -> dict[str, Any]:
    """Build ComfyUI native TRELLIS.2 workflow (MIT/Apache/DINOv3 only — NO Hunyuan3D, NO Pixal3D)."""
    tier = TIERS_3D[tier_3d_id]
    wf: dict[str, Any] = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {
            "class_type": "LoadBackgroundRemovalModel",
            "inputs": {"bg_removal_name": ARTIFACTS["birefnet_bg"].filename},
        },
        "3": {
            "class_type": "RemoveBackground",
            "inputs": {"bg_removal_model": ["2", 0], "image": ["1", 0], "resolution": 1024},
        },
        "4": {
            "class_type": "ImageCropToMask",
            "inputs": {
                "images": ["1", 0],
                "masks": ["3", 0],
                "width": 1024,
                "height": 1024,
                "pad_factor": 1.0,
                "grow_mask": 0,
                "background": "#000000",
            },
        },
        "5": {
            "class_type": "CLIPVisionLoader",
            "inputs": {"clip_name": ARTIFACTS["trellis2_dinov3"].filename},
        },
        "6": {
            "class_type": "Trellis2Conditioning",
            "inputs": {"clip_vision_model": ["5", 0], "image": ["4", 0]},
        },
        "7": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": tier.trellis_checkpoint, "weight_dtype": "default"},
        },
        "8": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": ARTIFACTS["trellis2_shape_vae"].filename},
        },
        "9": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": ARTIFACTS["trellis2_texture_vae"].filename},
        },
        "10": {
            "class_type": "CFGOverride",
            "inputs": {"model": ["7", 0], "cfg": 1.0, "start_percent": 0.667, "end_percent": 1.0},
        },
        "11": {
            "class_type": "RescaleCFG",
            "inputs": {"model": ["10", 0], "multiplier": 0.7},
        },
        "12": {
            "class_type": "ModelSamplingSD3",
            "inputs": {"model": ["11", 0], "shift": 5.0},
        },
        "20": {"class_type": "EmptyTrellis2LatentStructure", "inputs": {"batch_size": 1}},
        "21": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["12", 0],
                "seed": int(seed),
                "steps": 12,
                "cfg": 7.5,
                "sampler_name": "euler",
                "scheduler": "normal",
                "positive": ["6", 0],
                "negative": ["6", 1],
                "latent_image": ["20", 0],
                "denoise": 1.0,
            },
        },
        "22": {
            "class_type": "VaeDecodeStructureTrellis2",
            "inputs": {"samples": ["21", 0], "vae": ["8", 0], "resolution": "32"},
        },
        "23": {
            "class_type": "Trellis2ShapeStage",
            "inputs": {"positive": ["6", 0], "negative": ["6", 1], "voxel": ["22", 0]},
        },
        "24": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["7", 0],
                "seed": int(seed),
                "steps": tier.shape_steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "positive": ["23", 0],
                "negative": ["23", 1],
                "latent_image": ["23", 2],
                "denoise": 1.0,
            },
        },
        "25": {
            "class_type": "Trellis2UpsampleStage",
            "inputs": {
                "positive": ["23", 0],
                "negative": ["23", 1],
                "shape_latent": ["24", 0],
                "vae": ["8", 0],
                "target_resolution": tier.target_resolution,
            },
        },
        "26": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["7", 0],
                "seed": int(seed),
                "steps": tier.shape_steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "positive": ["25", 0],
                "negative": ["25", 1],
                "latent_image": ["25", 2],
                "denoise": 1.0,
            },
        },
        "27": {
            "class_type": "VaeDecodeShapeTrellis",
            "inputs": {"samples": ["26", 0], "vae": ["8", 0]},
        },
        "28": {
            "class_type": "Trellis2TextureStage",
            "inputs": {"positive": ["25", 0], "negative": ["25", 1], "shape_latent": ["26", 0]},
        },
        "29": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["7", 0],
                "seed": int(seed) + 1,
                "steps": 12,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "positive": ["28", 0],
                "negative": ["28", 1],
                "latent_image": ["28", 2],
                "denoise": 1.0,
            },
        },
        "30": {
            "class_type": "VaeDecodeTextureTrellis",
            "inputs": {"samples": ["29", 0], "vae": ["9", 0], "shape_subdivides": ["27", 1]},
        },
        "41": {
            "class_type": "RemeshMesh",
            "inputs": {
                "mesh": ["27", 0],
                "resolution": 512 if tier_3d_id == "3d_fast" else 768,
                "sign_mode": "solid",
                "sign_mode.fill": 20.0,
                "sign_mode.qef": False,
                "band": 1.0,
                "project_back": 0.0,
                "fix_poles": False,
                "smooth_iters": 4,
                "drop_small_components": 0.01,
                "precluster_max_verts": 20000000,
            },
        },
        "42": {
            "class_type": "DecimateMesh",
            "inputs": {
                "mesh": ["41", 0],
                "target_face_count": tier.target_faces,
                "placement_mode": "midpoint",
            },
        },
        "43": {
            "class_type": "MeshSmoothNormals",
            "inputs": {"mesh": ["42", 0], "crease_angle": 35.0},
        },
        "44": {
            "class_type": "UnwrapMesh",
            "inputs": {
                "mesh": ["43", 0],
                "segmenter": "pec",
                "resolution": tier.texture_size,
                "padding": 1,
                "weld_distance": 0.0002,
            },
        },
        "45": {
            "class_type": "BakeTextureFromVoxel",
            "inputs": {
                "mesh": ["44", 0],
                "voxel_colors": ["30", 0],
                "texture_size": tier.texture_size,
                "reference_mesh": ["27", 0],
            },
        },
        "46": {
            "class_type": "ApplyTextureToMesh",
            "inputs": {
                "mesh": ["44", 0],
                "base_color": ["45", 0],
                "metallic": ["45", 1],
                "roughness": ["45", 2],
            },
        },
        "47": {
            "class_type": "RenderMesh",
            "inputs": {
                "mesh": ["46", 0],
                "mode": "texture",
                "width": 768,
                "height": 768,
                "background": "#f3f1ec",
            },
        },
        "48": {
            "class_type": "SaveImage",
            "inputs": {"images": ["47", 0], "filename_prefix": f"{filename_prefix}_preview"},
        },
        "49": {
            "class_type": "SaveGLB",
            "inputs": {"mesh": ["46", 0], "filename_prefix": filename_prefix},
        },
    }
    return wf
