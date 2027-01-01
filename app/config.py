"""Global configuration, directory paths, and locked low-poly prompt templates."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_DIR = ROOT_DIR / "app"
FRONTEND_DIR = APP_DIR / "frontend"
MODELS_DIR = Path(os.environ.get("LPCC_MODELS_DIR", ROOT_DIR / "models"))
OUTPUT_DIR = Path(os.environ.get("LPCC_OUTPUT_DIR", ROOT_DIR / "output"))
RUNTIME_DIR = Path(os.environ.get("LPCC_RUNTIME_DIR", ROOT_DIR / "runtime"))
ASSETS_DIR = ROOT_DIR / "assets"
SAMPLES_DIR = ASSETS_DIR / "samples"
LOGS_DIR = Path(os.environ.get("LPCC_LOGS_DIR", ROOT_DIR / "logs"))
COMFY_LOG_FILE = LOGS_DIR / "comfyui.log"
UI_LOG_FILE = LOGS_DIR / "ui.log"
SETUP_LOG_FILE = LOGS_DIR / "setup.log"
COMFY_PID_FILE = LOGS_DIR / "comfyui.pid"
UI_PID_FILE = LOGS_DIR / "ui.pid"
COMFY_DIR = RUNTIME_DIR / "ComfyUI"

SERVER_HOST = os.environ.get("LPCC_HOST", "127.0.0.1")
SERVER_PORT = int(os.environ.get("LPCC_PORT", "7860"))
COMFY_HOST = os.environ.get("LPCC_COMFY_HOST", "127.0.0.1")
COMFY_PORT = int(os.environ.get("LPCC_COMFY_PORT", "8188"))
COMFY_URL = f"http://{COMFY_HOST}:{COMFY_PORT}"

# Locked style definition matching user requirements
LOCKED_LOWPOLY_POSITIVE = (
    "slim faceted low-poly 3D game character, flat-shaded triangles, crisp polygonal facets, "
    "faceless or minimal stylized face, soft pastel colours, full body head-to-toe visible, "
    "standing upright in clean A-pose, arms angled slightly down, legs straight apart, "
    "plain light studio background, clean indie 3D game-render look, orthographic neutral lighting"
)

LOCKED_LOWPOLY_NEGATIVE = (
    "photorealistic, skin pores, realistic photography, smooth subsurface scattering, "
    "high poly sculpt, zbrush pores, detailed facial features, realistic eyes, anime cel shading, "
    "2d illustration, sketch, cropped feet, cropped head, multiple characters, text, watermark, "
    "cluttered background, dark background, cast shadow clutter, dramatic chiaroscuro, blurry, deformed limbs"
)

SPECIES_LOWER_BODY_PROMPTS: dict[str, str] = {
    "human": "human legs and simple boots or bare feet in A-pose",
    "cow": "stylized low-poly bovine cow legs with cloven hooves and lower calf fur",
    "goat": "stylized low-poly satyr goat legs with reverse-jointed hocks and hooves",
    "chicken": "stylized low-poly avian bird legs with scaled ankles and three-toed claws",
    "centaur": "horse centaur-style quadruped equine lower body with four horse legs and hooves, human upper torso seamlessly joined at waist",
}

HAIR_STYLE_PROMPTS: dict[str, str] = {
    "keep": "",
    "short": "short cropped faceted hair",
    "long": "long flowing faceted hair",
    "bob": "clean geometric bob haircut",
    "ponytail": "tied-back faceted ponytail",
    "braids": "stylized twin braids",
    "mohawk": "bold geometric mohawk",
    "bald": "completely bald smooth faceted head",
}


def ensure_runtime_dirs() -> None:
    """Create standard model, output, and runtime subdirectories."""
    for sub in (
        "checkpoints",
        "vae",
        "loras",
        "controlnet",
        "ipadapter",
        "clip_vision",
        "diffusion_models",
        "background_removal",
        "unirig",
    ):
        (MODELS_DIR / sub).mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "2d").mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "turnarounds").mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "3d").mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "uploads").mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def build_character_prompt(
    base_prompt: str,
    hair_style: str = "keep",
    hair_color: str = "",
    skin_color: str = "",
    outfit_color: str = "",
    horns: bool = False,
    tail: bool = False,
    species_lower: str = "human",
    view_angle: str = "front",
) -> tuple[str, str]:
    """Assemble locked low-poly prompt + character creator mutations."""
    parts: list[str] = []
    if view_angle == "side":
        parts.append("strict side profile orthographic view facing right, full body visible")
    elif view_angle == "back":
        parts.append("strict back view from behind, full body visible, A-pose")
    elif view_angle == "turnaround":
        parts.append("character turnaround reference sheet showing front view, side profile view, and back view side by side, matching proportions")
    else:
        parts.append("front view facing forward, full body A-pose")

    cleaned = (base_prompt or "fantasy villager character").strip().rstrip(",")
    parts.append(cleaned)

    hair_desc = HAIR_STYLE_PROMPTS.get(hair_style, "")
    if hair_desc and hair_color and hair_style != "bald":
        parts.append(f"{hair_color} {hair_desc}")
    elif hair_desc:
        parts.append(hair_desc)
    elif hair_color:
        parts.append(f"{hair_color} hair")

    if skin_color:
        parts.append(f"{skin_color} skin tone")
    if outfit_color:
        parts.append(f"{outfit_color} coloured outfit and clothing")

    neg_extra: list[str] = []
    if horns:
        parts.append("prominent stylized low-poly curved horns on head")
    else:
        neg_extra.append("horns, antlers")

    if tail:
        parts.append("visible stylized low-poly tail")
    else:
        neg_extra.append("tail")

    lower_desc = SPECIES_LOWER_BODY_PROMPTS.get(species_lower, SPECIES_LOWER_BODY_PROMPTS["human"])
    parts.append(lower_desc)

    parts.append(LOCKED_LOWPOLY_POSITIVE)
    positive = ", ".join(p for p in parts if p)
    negative = LOCKED_LOWPOLY_NEGATIVE + (", " + ", ".join(neg_extra) if neg_extra else "")
    return positive, negative
