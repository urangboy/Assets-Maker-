"""Mesh2Motion-style A-Pose Humanoid Auto-Rigger (zero extra VRAM, Godot Skeleton3D naming)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import trimesh


@dataclass
class BoneDef:
    name: str
    parent: int | None
    head: np.ndarray  # world-space rest joint position (x, y, z)
    tail: np.ndarray  # child reference endpoint for capsule skinning


@dataclass
class RiggedMeshData:
    positions: np.ndarray      # (V, 3) float32
    normals: np.ndarray        # (V, 3) float32
    uvs: np.ndarray | None     # (V, 2) float32
    colors: np.ndarray | None  # (V, 4) float32
    indices: np.ndarray        # (F * 3,) uint32
    bones: list[BoneDef]
    joints: np.ndarray         # (V, 4) uint16
    weights: np.ndarray        # (V, 4) float32
    texture_png: bytes | None
    rig_method_used: str


def _normalize_mesh_to_apose_meters(mesh: trimesh.Trimesh, target_height: float = 1.75) -> trimesh.Trimesh:
    m = mesh.copy()
    verts = np.asarray(m.vertices, dtype=np.float64)
    if len(verts) == 0:
        raise ValueError("Input mesh has zero vertices.")

    bounds = verts.max(axis=0) - verts.min(axis=0)
    height = float(bounds[1])
    if height < 1e-5:
        raise ValueError("Input mesh height is near zero.")

    scale = target_height / height
    verts *= scale
    min_y = verts[:, 1].min()
    center_x = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    center_z = 0.5 * (verts[:, 2].min() + verts[:, 2].max())
    verts[:, 0] -= center_x
    verts[:, 1] -= min_y
    verts[:, 2] -= center_z
    m.vertices = verts
    return m


def _segment_point_distance(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Vectorized point-to-segment distance for p: (N, 3) to segment a->b: (3,)."""
    ab = b - a
    ab_len2 = float(np.dot(ab, ab))
    if ab_len2 < 1e-8:
        return np.linalg.norm(p - a[None, :], axis=1)
    t = np.clip(np.sum((p - a[None, :]) * ab[None, :], axis=1) / ab_len2, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(p - proj, axis=1)


def _estimate_apose_bones(verts: np.ndarray) -> list[BoneDef]:
    """Fit a 19-bone Godot-compatible Humanoid Skeleton inside an A-pose mesh."""
    h = float(verts[:, 1].max())
    min_x = float(verts[:, 0].min())
    max_x = float(verts[:, 0].max())
    half_span = max(0.35, 0.5 * (max_x - min_x))

    # Measure shoulder height band & torso half-width so arms/legs fit tightly
    torso_band = verts[(verts[:, 1] >= h * 0.52) & (verts[:, 1] <= h * 0.80)]
    if len(torso_band) > 10:
        shoulder_y = float(np.percentile(torso_band[:, 1], 88))
        torso_core = torso_band[np.abs(torso_band[:, 0]) < half_span * 0.45]
        shoulder_x = float(np.clip(np.percentile(np.abs(torso_core[:, 0]), 85) if len(torso_core) > 8 else 0.16, 0.11, 0.24))
    else:
        shoulder_y = h * 0.78
        shoulder_x = 0.16

    arm_band = verts[(verts[:, 1] >= h * 0.42) & (verts[:, 1] <= shoulder_y + 0.04)]
    left_arm_pts = arm_band[arm_band[:, 0] > shoulder_x * 1.1]
    right_arm_pts = arm_band[arm_band[:, 0] < -shoulder_x * 1.1]

    def _hand_pos(pts: np.ndarray, sign: float) -> np.ndarray:
        if len(pts) > 8:
            # Furthest point along X
            idx = int(np.argmax(pts[:, 0] * sign))
            return np.array([float(pts[idx, 0]), float(pts[idx, 1]), float(np.median(pts[:, 2]))], dtype=np.float32)
        return np.array([sign * min(0.56, half_span * 0.88), h * 0.53, 0.0], dtype=np.float32)

    l_hand = _hand_pos(left_arm_pts, +1.0)
    r_hand = _hand_pos(right_arm_pts, -1.0)
    l_shoulder = np.array([shoulder_x, shoulder_y, 0.0], dtype=np.float32)
    r_shoulder = np.array([-shoulder_x, shoulder_y, 0.0], dtype=np.float32)
    l_elbow = 0.52 * l_shoulder + 0.48 * l_hand
    r_elbow = 0.52 * r_shoulder + 0.48 * r_hand

    # Measure leg X offset from lower half
    leg_band = verts[(verts[:, 1] >= h * 0.06) & (verts[:, 1] <= h * 0.44)]
    hip_x = 0.10
    if len(leg_band) > 20:
        l_leg = leg_band[leg_band[:, 0] > 0.02]
        if len(l_leg) > 6:
            hip_x = float(np.clip(np.median(l_leg[:, 0]), 0.07, 0.15))

    hips = np.array([0.0, h * 0.51, 0.0], dtype=np.float32)
    spine = np.array([0.0, h * 0.59, 0.0], dtype=np.float32)
    chest = np.array([0.0, h * 0.72, 0.0], dtype=np.float32)
    neck = np.array([0.0, h * 0.82, 0.0], dtype=np.float32)
    head = np.array([0.0, h * 0.88, 0.0], dtype=np.float32)
    head_top = np.array([0.0, h * 0.99, 0.0], dtype=np.float32)

    l_clav = np.array([shoulder_x * 0.45, shoulder_y - 0.01, 0.0], dtype=np.float32)
    r_clav = np.array([-shoulder_x * 0.45, shoulder_y - 0.01, 0.0], dtype=np.float32)

    l_hip = np.array([hip_x, h * 0.49, 0.0], dtype=np.float32)
    r_hip = np.array([-hip_x, h * 0.49, 0.0], dtype=np.float32)
    l_knee = np.array([hip_x * 1.05, h * 0.27, 0.01], dtype=np.float32)
    r_knee = np.array([-hip_x * 1.05, h * 0.27, 0.01], dtype=np.float32)
    l_foot = np.array([hip_x * 1.08, h * 0.05, 0.0], dtype=np.float32)
    r_foot = np.array([-hip_x * 1.08, h * 0.05, 0.0], dtype=np.float32)
    l_toe = np.array([hip_x * 1.08, 0.0, 0.08], dtype=np.float32)
    r_toe = np.array([-hip_x * 1.08, 0.0, 0.08], dtype=np.float32)

    return [
        BoneDef("Hips", None, hips, spine),                 # 0
        BoneDef("Spine", 0, spine, chest),                  # 1
        BoneDef("Chest", 1, chest, neck),                   # 2
        BoneDef("Neck", 2, neck, head),                     # 3
        BoneDef("Head", 3, head, head_top),                 # 4
        BoneDef("LeftShoulder", 2, l_clav, l_shoulder),     # 5
        BoneDef("LeftUpperArm", 5, l_shoulder, l_elbow),    # 6
        BoneDef("LeftLowerArm", 6, l_elbow, l_hand),        # 7
        BoneDef("LeftHand", 7, l_hand, l_hand + np.array([0.07, -0.04, 0.0], dtype=np.float32)),  # 8
        BoneDef("RightShoulder", 2, r_clav, r_shoulder),    # 9
        BoneDef("RightUpperArm", 9, r_shoulder, r_elbow),   # 10
        BoneDef("RightLowerArm", 10, r_elbow, r_hand),      # 11
        BoneDef("RightHand", 11, r_hand, r_hand + np.array([-0.07, -0.04, 0.0], dtype=np.float32)),  # 12
        BoneDef("LeftUpperLeg", 0, l_hip, l_knee),          # 13
        BoneDef("LeftLowerLeg", 13, l_knee, l_foot),        # 14
        BoneDef("LeftFoot", 14, l_foot, l_toe),             # 15
        BoneDef("RightUpperLeg", 0, r_hip, r_knee),         # 16
        BoneDef("RightLowerLeg", 16, r_knee, r_foot),       # 17
        BoneDef("RightFoot", 17, r_foot, r_toe),            # 18
    ]


def _compute_skin_weights(verts: np.ndarray, bones: list[BoneDef]) -> tuple[np.ndarray, np.ndarray]:
    """Compute smooth capsule-distance LBS weights with anatomical A-pose separation."""
    n = len(verts)
    b_count = len(bones)
    dists = np.zeros((n, b_count), dtype=np.float32)

    shoulder_x = float(abs(bones[6].head[0]))
    hips_y = float(bones[0].head[1])

    for bi, bone in enumerate(bones):
        d = _segment_point_distance(verts, bone.head, bone.tail)
        # Anatomical guards prevent A-pose arms leaking into hips/torso or left leg leaking to right leg
        if bi in (6, 7, 8):  # Left arm
            mask_wrong_side = verts[:, 0] < shoulder_x * 0.72
            d = np.where(mask_wrong_side, d + 0.85, d)
        elif bi in (10, 11, 12):  # Right arm
            mask_wrong_side = verts[:, 0] > -shoulder_x * 0.72
            d = np.where(mask_wrong_side, d + 0.85, d)
        elif bi in (13, 14, 15):  # Left leg
            d = np.where((verts[:, 0] < -0.01) | (verts[:, 1] > hips_y + 0.08), d + 0.85, d)
        elif bi in (16, 17, 18):  # Right leg
            d = np.where((verts[:, 0] > 0.01) | (verts[:, 1] > hips_y + 0.08), d + 0.85, d)
        elif bi in (1, 2, 3, 4):  # Torso/Head
            d = np.where(np.abs(verts[:, 0]) > shoulder_x * 1.15, d + 0.65, d)
        dists[:, bi] = d

    # Sharp inverse-power heat falloff
    raw = 1.0 / np.power(dists + 0.028, 4.2)
    top_idx = np.argsort(-raw, axis=1)[:, :4]
    top_w = np.take_along_axis(raw, top_idx, axis=1)
    sums = np.maximum(1e-8, top_w.sum(axis=1, keepdims=True))
    top_w = (top_w / sums).astype(np.float32)
    return top_idx.astype(np.uint16), top_w


def _extract_trimesh(input_obj: Any) -> tuple[trimesh.Trimesh, bytes | None]:
    tex_png: bytes | None = None
    if isinstance(input_obj, trimesh.Scene):
        geoms = [g for g in input_obj.geometry.values() if isinstance(g, trimesh.Trimesh)]
        if not geoms:
            raise ValueError("3D scene contains no triangular mesh geometry.")
        mesh = trimesh.util.concatenate(geoms)
    elif isinstance(input_obj, trimesh.Trimesh):
        mesh = input_obj
    else:
        raise ValueError(f"Unsupported mesh type: {type(input_obj)}")

    # Extract embedded baseColor texture if present
    try:
        vis = mesh.visual
        if hasattr(vis, "material") and getattr(vis.material, "baseColorTexture", None) is not None:
            from io import BytesIO
            buf = BytesIO()
            vis.material.baseColorTexture.save(buf, format="PNG")
            tex_png = buf.getvalue()
    except Exception:
        tex_png = None

    return mesh, tex_png


def auto_rig_humanoid_mesh(glb_bytes: bytes, rig_method_used: str = "Mesh2Motion-Style A-Pose Auto-Rig") -> RiggedMeshData:
    """Load an unrigged GLB, normalize to 1.75m A-pose, fit 19-bone skeleton, and compute skin weights."""
    from io import BytesIO

    loaded = trimesh.load(BytesIO(glb_bytes), file_type="glb")
    raw_mesh, tex_png = _extract_trimesh(loaded)
    mesh = _normalize_mesh_to_apose_meters(raw_mesh, target_height=1.75)

    positions = np.asarray(mesh.vertices, dtype=np.float32)
    normals = np.asarray(mesh.vertex_normals, dtype=np.float32)
    indices = np.asarray(mesh.faces, dtype=np.uint32).reshape(-1)

    uvs = None
    colors = None
    if hasattr(mesh.visual, "uv") and mesh.visual.uv is not None and len(mesh.visual.uv) == len(positions):
        uvs = np.asarray(mesh.visual.uv, dtype=np.float32)
    if hasattr(mesh.visual, "vertex_colors") and mesh.visual.vertex_colors is not None and len(mesh.visual.vertex_colors) == len(positions):
        vc = np.asarray(mesh.visual.vertex_colors, dtype=np.float32)
        if vc.max() > 1.0:
            vc = vc / 255.0
        if vc.shape[1] == 3:
            vc = np.concatenate([vc, np.ones((len(vc), 1), dtype=np.float32)], axis=1)
        colors = vc

    bones = _estimate_apose_bones(positions)
    joints, weights = _compute_skin_weights(positions, bones)

    return RiggedMeshData(
        positions=positions,
        normals=normals,
        uvs=uvs,
        colors=colors,
        indices=indices,
        bones=bones,
        joints=joints,
        weights=weights,
        texture_png=tex_png,
        rig_method_used=rig_method_used,
    )
