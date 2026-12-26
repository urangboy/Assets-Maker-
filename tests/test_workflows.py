"""Validate ComfyUI workflow JSON structure, prompt builder, and image utilities."""

from __future__ import annotations

from io import BytesIO
from PIL import Image

from app.config import SPECIES_LOWER_BODY_PROMPTS, build_character_prompt
from app.image_utils import ensure_openpose_guides, remove_studio_background_pil, split_turnaround_sheet
from app.workflows import (
    build_image_to_lowpoly_workflow,
    build_text_to_lowpoly_workflow,
    build_transparent_png_workflow,
    build_trellis2_3d_workflow,
    build_turnaround_workflow,
)


def _assert_valid_graph(wf: dict):
    assert len(wf) >= 2
    for nid, node in wf.items():
        assert "class_type" in node and isinstance(node["class_type"], str)
        assert "inputs" in node and isinstance(node["inputs"], dict)
        for val in node["inputs"].values():
            if isinstance(val, list) and len(val) == 2 and isinstance(val[0], str):
                assert val[0] in wf, f"Broken node link {val[0]} in node {nid} ({node['class_type']})"


def test_character_prompt_mutations_and_species():
    for sp in SPECIES_LOWER_BODY_PROMPTS:
        pos, neg = build_character_prompt(
            "medieval farmer",
            hair_style="braids",
            hair_color="pastel pink",
            skin_color="warm tan",
            outfit_color="sage green",
            horns=True,
            tail=True,
            species_lower=sp,
        )
        assert "low-poly" in pos
        assert "A-pose" in pos
        assert "pastel pink stylized twin braids" in pos
        assert "warm tan skin tone" in pos
        assert "sage green coloured outfit" in pos
        assert "horns" in pos
        assert "tail" in pos
        assert "horns" not in neg

    pos_no, neg_no = build_character_prompt("knight", horns=False, tail=False)
    assert "horns" in neg_no and "tail" in neg_no


def test_all_2d_and_3d_comfy_workflows():
    for tier in ("low", "medium", "high", "ultra"):
        wf_txt = build_text_to_lowpoly_workflow(
            "female demon farmer",
            tier_id=tier,  # type: ignore[arg-type]
            style_image_name="style.png",
            pose_image_name="apose.png",
            transparent_bg=True,
        )
        _assert_valid_graph(wf_txt)

        wf_img = build_image_to_lowpoly_workflow(
            "input.png",
            tier_id=tier,  # type: ignore[arg-type]
            style_image_name="style.png",
            transparent_bg=True,
        )
        _assert_valid_graph(wf_img)

    wf_turn = build_turnaround_workflow("char.png", "demon farmer", tier_id="high", pose_sheet_image_name="turn.png")
    _assert_valid_graph(wf_turn)

    wf_cut = build_transparent_png_workflow("char.png")
    _assert_valid_graph(wf_cut)
    classes = [n["class_type"] for n in wf_cut.values()]
    assert "LoadBackgroundRemovalModel" in classes
    assert "InvertMask" in classes and "JoinImageWithAlpha" in classes

    for t3d in ("3d_fast", "3d_high", "3d_ultra"):
        wf_3d = build_trellis2_3d_workflow("char.png", tier_3d_id=t3d)  # type: ignore[arg-type]
        _assert_valid_graph(wf_3d)
        classes3d = [n["class_type"] for n in wf_3d.values()]
        assert "Trellis2Conditioning" in classes3d
        assert "SaveGLB" in classes3d
        assert "RenderMesh" in classes3d
        assert all("hunyuan" not in c.lower() and "pixal" not in c.lower() for c in classes3d)


def test_image_utilities_guides_cutout_and_turnaround_split():
    apose, turn = ensure_openpose_guides()
    assert apose.exists() and turn.exists()

    # Create synthetic studio character image on light gray bg and verify alpha cutout
    img = Image.new("RGB", (128, 128), (240, 240, 240))
    for x in range(44, 84):
        for y in range(24, 110):
            img.putpixel((x, y), (90, 140, 120))
    buf = BytesIO()
    img.save(buf, format="PNG")
    cut = remove_studio_background_pil(buf.getvalue())
    out_img = Image.open(BytesIO(cut))
    assert out_img.mode == "RGBA"
    assert out_img.getpixel((4, 4))[3] == 0
    assert out_img.getpixel((64, 64))[3] == 255

    # Split 3-panel turnaround sheet
    sheet = Image.new("RGB", (300, 100), (235, 235, 235))
    sbuf = BytesIO()
    sheet.save(sbuf, format="PNG")
    parts = split_turnaround_sheet(sbuf.getvalue())
    assert set(parts.keys()) == {"front", "side", "back"}
    assert Image.open(BytesIO(parts["front"])).size == (100, 100)
