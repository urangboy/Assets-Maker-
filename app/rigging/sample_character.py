"""Builds genuine faceted low-poly sample meshes and clean test input images for verification."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import trimesh

from ..config import SAMPLES_DIR


def _part_box(extents: tuple[float, float, float], pos: tuple[float, float, float], rgba: tuple[int, int, int, int], rot_z: float = 0.0) -> trimesh.Trimesh:
    box = trimesh.creation.box(extents=extents)
    if abs(rot_z) > 1e-4:
        mat = trimesh.transformations.rotation_matrix(rot_z, [0, 0, 1])
        box.apply_transform(mat)
    box.apply_translation(pos)
    # Split vertices per face so flat shading facets stay crisp!
    box.unmerge_vertices()
    vc = np.tile(np.array(rgba, dtype=np.uint8), (len(box.vertices), 1))
    box.visual.vertex_colors = vc
    return box


def _part_cone(radius: float, height: float, sections: int, pos: tuple[float, float, float], rgba: tuple[int, int, int, int], rot_z: float = 0.0) -> trimesh.Trimesh:
    cone = trimesh.creation.cone(radius=radius, height=height, sections=sections)
    if abs(rot_z) > 1e-4:
        cone.apply_transform(trimesh.transformations.rotation_matrix(rot_z, [0, 0, 1]))
    cone.apply_translation(pos)
    cone.unmerge_vertices()
    cone.visual.vertex_colors = np.tile(np.array(rgba, dtype=np.uint8), (len(cone.vertices), 1))
    return cone


def create_sample_lowpoly_character_glb(output_path: Path | None = None) -> bytes:
    """Create a genuine faceted A-pose low-poly humanoid mesh (demon farmer) as unrigged GLB bytes."""
    skin = (232, 168, 152, 255)      # soft pastel coral skin
    hair = (72, 58, 86, 255)         # muted plum hair
    tunic = (152, 190, 166, 255)     # soft sage medieval kurta
    pants = (118, 128, 154, 255)     # soft slate trousers
    rope = (212, 184, 134, 255)      # rope belt
    boots = (98, 76, 68, 255)        # warm brown boots
    horn = (236, 224, 198, 255)      # ivory horns

    parts = [
        # Head + hair cap + curved low-poly horns
        _part_box((0.21, 0.23, 0.20), (0.0, 1.56, 0.0), skin),
        _part_box((0.23, 0.11, 0.22), (0.0, 1.66, -0.01), hair),
        _part_cone(0.036, 0.15, 5, (-0.11, 1.72, 0.01), horn, rot_z=0.45),
        _part_cone(0.036, 0.15, 5, (0.11, 1.72, 0.01), horn, rot_z=-0.45),
        # Neck + Torso (Kurta) + Rope belt + Tunic hem
        _part_box((0.09, 0.09, 0.09), (0.0, 1.42, 0.0), skin),
        _part_box((0.32, 0.40, 0.19), (0.0, 1.19, 0.0), tunic),
        _part_box((0.34, 0.06, 0.21), (0.0, 0.99, 0.0), rope),
        _part_box((0.35, 0.22, 0.21), (0.0, 0.87, 0.0), tunic),
        # Left & Right A-pose arms (upper + lower + hand)
        _part_box((0.09, 0.27, 0.09), (0.26, 1.24, 0.0), tunic, rot_z=0.48),
        _part_box((0.075, 0.26, 0.075), (0.40, 1.00, 0.0), skin, rot_z=0.48),
        _part_box((0.075, 0.09, 0.065), (0.49, 0.85, 0.0), skin, rot_z=0.48),
        _part_box((0.09, 0.27, 0.09), (-0.26, 1.24, 0.0), tunic, rot_z=-0.48),
        _part_box((0.075, 0.26, 0.075), (-0.40, 1.00, 0.0), skin, rot_z=-0.48),
        _part_box((0.075, 0.09, 0.065), (-0.49, 0.85, 0.0), skin, rot_z=-0.48),
        # Legs + Boots
        _part_box((0.12, 0.36, 0.12), (0.10, 0.62, 0.0), pants),
        _part_box((0.10, 0.35, 0.10), (0.10, 0.29, 0.0), pants),
        _part_box((0.11, 0.11, 0.18), (0.10, 0.055, 0.03), boots),
        _part_box((0.12, 0.36, 0.12), (-0.10, 0.62, 0.0), pants),
        _part_box((0.10, 0.35, 0.10), (-0.10, 0.29, 0.0), pants),
        _part_box((0.11, 0.11, 0.18), (-0.10, 0.055, 0.03), boots),
    ]

    combined = trimesh.util.concatenate(parts)
    glb_bytes = trimesh.exchange.gltf.export_glb(combined)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(glb_bytes)
    return glb_bytes


def create_sample_character_images() -> dict[str, Path]:
    """Create bundled sample images (realistic test portrait/figure + low-poly reference previews)."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Sample realistic-style character input card (for testing Image-to-LowPoly upload without user files)
    input_path = SAMPLES_DIR / "sample_character_input.png"
    if not input_path.exists():
        img = Image.new("RGB", (512, 512), (225, 228, 232))
        d = ImageDraw.Draw(img)
        # Soft shaded studio figure silhouette
        d.ellipse((218, 42, 294, 122), fill=(214, 172, 152))   # head
        d.arc((212, 34, 300, 108), 180, 360, fill=(68, 48, 42), width=14)
        d.polygon([(202, 130), (310, 130), (328, 295), (184, 295)], fill=(72, 108, 128))  # tunic
        d.rectangle((186, 224, 326, 240), fill=(166, 124, 84))  # belt
        d.polygon([(202, 135), (144, 248), (164, 258), (212, 165)], fill=(214, 172, 152))  # R arm
        d.polygon([(310, 135), (368, 248), (348, 258), (300, 165)], fill=(214, 172, 152))  # L arm
        d.rectangle((212, 295, 246, 442), fill=(58, 66, 82))    # R leg
        d.rectangle((266, 295, 300, 442), fill=(58, 66, 82))    # L leg
        d.rectangle((208, 438, 250, 468), fill=(84, 58, 46))    # R boot
        d.rectangle((262, 438, 304, 468), fill=(84, 58, 46))    # L boot
        img.save(input_path)

    # 2. Sample faceted low-poly style reference image
    style_path = SAMPLES_DIR / "sample_lowpoly_style_ref.png"
    if not style_path.exists():
        img = Image.new("RGB", (512, 512), (240, 238, 232))
        d = ImageDraw.Draw(img)
        # Faceted pastel polygon swatches showing crisp triangle shading
        tris = [
            ([(256, 70), (210, 140), (256, 155)], (242, 198, 182)),
            ([(256, 70), (302, 140), (256, 155)], (226, 176, 160)),
            ([(210, 140), (256, 155), (256, 280), (190, 260)], (166, 204, 184)),
            ([(302, 140), (256, 155), (256, 280), (322, 260)], (142, 182, 162)),
            ([(190, 260), (256, 280), (244, 440), (198, 430)], (140, 156, 186)),
            ([(322, 260), (256, 280), (268, 440), (314, 430)], (118, 134, 164)),
        ]
        for poly, col in tris:
            d.polygon(poly, fill=col)
        img.save(style_path)

    return {"input": input_path, "style": style_path}
