"""Verify Phase 2 rigging, Idle/Walk animations, and uncompressed Godot-ready GLB export."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.rigging.animations import build_idle_and_walk_animations
from app.rigging.glb_exporter import export_rigged_glb, validate_glb
from app.rigging.humanoid_rig import auto_rig_humanoid_mesh
from app.rigging.sample_character import create_sample_lowpoly_character_glb
from app.rigging.unirig_bridge import rig_and_animate_glb


def test_humanoid_rig_and_uncompressed_godot_glb(tmp_path: Path):
    raw_glb = create_sample_lowpoly_character_glb()
    rigged = auto_rig_humanoid_mesh(raw_glb)

    assert len(rigged.bones) == 19
    assert rigged.bones[0].name == "Hips"
    assert rigged.positions.shape[0] > 100
    # Normalized weights must sum to ~1.0 for every vertex
    row_sums = rigged.weights.sum(axis=1)
    assert np.allclose(row_sums, 1.0, atol=1e-4)

    clips = build_idle_and_walk_animations(rigged.bones)
    assert [c.name for c in clips] == ["Idle", "Walk"]
    for clip in clips:
        for tr in clip.tracks:
            assert tr.times[0] == 0.0
            if tr.rotations is not None:
                assert np.allclose(tr.rotations[0], tr.rotations[-1], atol=1e-4)

    out_glb = tmp_path / "character_godot.glb"
    export_rigged_glb(rigged, clips, out_glb)
    stats = validate_glb(out_glb)
    assert stats["valid"] is True
    assert stats["uncompressed"] is True
    assert stats["bones"] == 19
    assert stats["animations"] == ["Idle", "Walk"]
    assert stats["has_skin_weights"] is True
    assert stats["godot_ready"] is True


def test_unirig_bridge_fallback_when_weights_absent(tmp_path: Path):
    raw_glb = create_sample_lowpoly_character_glb()
    out_glb = tmp_path / "rigged_fallback.glb"
    notices: list[str] = []
    stats = rig_and_animate_glb(raw_glb, out_glb, tier_3d_id="3d_high", on_notice=notices.append)
    assert stats["godot_ready"] is True
    assert out_glb.exists()
