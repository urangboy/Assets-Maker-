"""CC0-style procedural Idle and Walk keyframe animation generator for Godot & Three.js."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .humanoid_rig import BoneDef


@dataclass
class BoneTrack:
    bone_index: int
    times: np.ndarray            # (K,) float32
    rotations: np.ndarray | None = None    # (K, 4) float32 XYZW quaternions
    translations: np.ndarray | None = None # (K, 3) float32 local bone translations


@dataclass
class AnimationClip:
    name: str
    duration: float
    tracks: list[BoneTrack]


def _euler_xyz_to_quat(rx: float, ry: float, rz: float) -> np.ndarray:
    """Convert Euler XYZ radians into glTF quaternion [x, y, z, w]."""
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)

    w = cx * cy * cz - sx * sy * sz
    x = sx * cy * cz + cx * sy * sz
    y = cx * sy * cz - sx * cy * sz
    z = cx * cy * sz + sx * sy * cz
    q = np.array([x, y, z, w], dtype=np.float32)
    n = float(np.linalg.norm(q))
    return q / n if n > 1e-8 else np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32)


def _bone_map(bones: list[BoneDef]) -> dict[str, int]:
    return {b.name: idx for idx, b in enumerate(bones)}


def build_idle_and_walk_animations(bones: list[BoneDef]) -> list[AnimationClip]:
    """Generate seamless looping 'Idle' and 'Walk' clips starting from an A-pose rest skeleton."""
    bmap = _bone_map(bones)

    # --- IDLE CLIP (2.4s loop, 25 keyframes) ---
    idle_steps = 25
    idle_dur = 2.4
    idle_times = np.linspace(0.0, idle_dur, idle_steps, dtype=np.float32)
    idle_tracks: list[BoneTrack] = []

    hips_rest = bones[bmap["Hips"]].head
    hips_trans = np.zeros((idle_steps, 3), dtype=np.float32)
    chest_rots = np.zeros((idle_steps, 4), dtype=np.float32)
    head_rots = np.zeros((idle_steps, 4), dtype=np.float32)
    l_arm_rots = np.zeros((idle_steps, 4), dtype=np.float32)
    r_arm_rots = np.zeros((idle_steps, 4), dtype=np.float32)
    l_fore_rots = np.zeros((idle_steps, 4), dtype=np.float32)
    r_fore_rots = np.zeros((idle_steps, 4), dtype=np.float32)

    for i, t in enumerate(idle_times):
        phase = (t / idle_dur) * 2.0 * math.pi
        breathe = math.sin(phase)
        sway = math.sin(phase * 0.5)  # closed loop? Wait: use 2*pi harmonics so frame[0] == frame[-1]
        sway = math.sin(phase)
        hips_trans[i] = hips_rest + np.array([0.008 * sway, 0.012 * breathe, 0.0], dtype=np.float32)
        chest_rots[i] = _euler_xyz_to_quat(0.035 * breathe, 0.025 * sway, 0.0)
        head_rots[i] = _euler_xyz_to_quat(-0.025 * breathe, 0.04 * math.sin(phase), 0.015 * sway)
        # Relax A-pose arms gently down into natural idle stance (~18 deg) + breathing sway
        l_arm_rots[i] = _euler_xyz_to_quat(0.04 * breathe, 0.0, -0.30 - 0.03 * breathe)
        r_arm_rots[i] = _euler_xyz_to_quat(0.04 * breathe, 0.0, 0.30 + 0.03 * breathe)
        l_fore_rots[i] = _euler_xyz_to_quat(-0.14, 0.0, -0.05)
        r_fore_rots[i] = _euler_xyz_to_quat(-0.14, 0.0, 0.05)

    idle_tracks.append(BoneTrack(bmap["Hips"], idle_times, translations=hips_trans))
    idle_tracks.append(BoneTrack(bmap["Chest"], idle_times, rotations=chest_rots))
    idle_tracks.append(BoneTrack(bmap["Head"], idle_times, rotations=head_rots))
    idle_tracks.append(BoneTrack(bmap["LeftUpperArm"], idle_times, rotations=l_arm_rots))
    idle_tracks.append(BoneTrack(bmap["RightUpperArm"], idle_times, rotations=r_arm_rots))
    idle_tracks.append(BoneTrack(bmap["LeftLowerArm"], idle_times, rotations=l_fore_rots))
    idle_tracks.append(BoneTrack(bmap["RightLowerArm"], idle_times, rotations=r_fore_rots))

    # --- WALK CLIP (1.0s loop, 25 keyframes) ---
    walk_steps = 25
    walk_dur = 1.0
    walk_times = np.linspace(0.0, walk_dur, walk_steps, dtype=np.float32)

    w_hips_t = np.zeros((walk_steps, 3), dtype=np.float32)
    w_hips_r = np.zeros((walk_steps, 4), dtype=np.float32)
    w_spine_r = np.zeros((walk_steps, 4), dtype=np.float32)
    w_l_thigh = np.zeros((walk_steps, 4), dtype=np.float32)
    w_r_thigh = np.zeros((walk_steps, 4), dtype=np.float32)
    w_l_shin = np.zeros((walk_steps, 4), dtype=np.float32)
    w_r_shin = np.zeros((walk_steps, 4), dtype=np.float32)
    w_l_foot = np.zeros((walk_steps, 4), dtype=np.float32)
    w_r_foot = np.zeros((walk_steps, 4), dtype=np.float32)
    w_l_arm = np.zeros((walk_steps, 4), dtype=np.float32)
    w_r_arm = np.zeros((walk_steps, 4), dtype=np.float32)
    w_l_fore = np.zeros((walk_steps, 4), dtype=np.float32)
    w_r_fore = np.zeros((walk_steps, 4), dtype=np.float32)

    for i, t in enumerate(walk_times):
        ph = (t / walk_dur) * 2.0 * math.pi
        s = math.sin(ph)
        c = math.cos(ph)
        bob = abs(math.sin(ph))  # double-frequency vertical stride bob
        w_hips_t[i] = hips_rest + np.array([0.015 * s, 0.032 * bob - 0.015, 0.0], dtype=np.float32)
        w_hips_r[i] = _euler_xyz_to_quat(0.03, 0.07 * s, 0.025 * c)
        w_spine_r[i] = _euler_xyz_to_quat(0.05, -0.09 * s, 0.0)

        # Left leg forward when sin(ph) > 0; right leg opposite
        w_l_thigh[i] = _euler_xyz_to_quat(-0.46 * s, 0.0, 0.02)
        w_r_thigh[i] = _euler_xyz_to_quat(0.46 * s, 0.0, -0.02)

        # Knees bend backward (+rx) during swing phase
        w_l_shin[i] = _euler_xyz_to_quat(0.55 * max(0.0, -c) + 0.08, 0.0, 0.0)
        w_r_shin[i] = _euler_xyz_to_quat(0.55 * max(0.0, c) + 0.08, 0.0, 0.0)
        w_l_foot[i] = _euler_xyz_to_quat(-0.18 * s, 0.0, 0.0)
        w_r_foot[i] = _euler_xyz_to_quat(0.18 * s, 0.0, 0.0)

        # Arms swing opposite to legs while tucked comfortably down from A-pose
        w_l_arm[i] = _euler_xyz_to_quat(0.40 * s, 0.0, -0.34)
        w_r_arm[i] = _euler_xyz_to_quat(-0.40 * s, 0.0, 0.34)
        w_l_fore[i] = _euler_xyz_to_quat(-0.28 + 0.14 * max(0.0, s), 0.0, -0.05)
        w_r_fore[i] = _euler_xyz_to_quat(-0.28 + 0.14 * max(0.0, -s), 0.0, 0.05)

    walk_tracks = [
        BoneTrack(bmap["Hips"], walk_times, rotations=w_hips_r, translations=w_hips_t),
        BoneTrack(bmap["Spine"], walk_times, rotations=w_spine_r),
        BoneTrack(bmap["LeftUpperLeg"], walk_times, rotations=w_l_thigh),
        BoneTrack(bmap["RightUpperLeg"], walk_times, rotations=w_r_thigh),
        BoneTrack(bmap["LeftLowerLeg"], walk_times, rotations=w_l_shin),
        BoneTrack(bmap["RightLowerLeg"], walk_times, rotations=w_r_shin),
        BoneTrack(bmap["LeftFoot"], walk_times, rotations=w_l_foot),
        BoneTrack(bmap["RightFoot"], walk_times, rotations=w_r_foot),
        BoneTrack(bmap["LeftUpperArm"], walk_times, rotations=w_l_arm),
        BoneTrack(bmap["RightUpperArm"], walk_times, rotations=w_r_arm),
        BoneTrack(bmap["LeftLowerArm"], walk_times, rotations=w_l_fore),
        BoneTrack(bmap["RightLowerArm"], walk_times, rotations=w_r_fore),
    ]

    return [
        AnimationClip(name="Idle", duration=idle_dur, tracks=idle_tracks),
        AnimationClip(name="Walk", duration=walk_dur, tracks=walk_tracks),
    ]
