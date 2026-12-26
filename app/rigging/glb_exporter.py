"""Uncompressed Godot-ready GLB binary writer and validator (zero Draco, Skeleton3D + AnimationPlayer ready)."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import numpy as np
import pygltflib

from .animations import AnimationClip
from .humanoid_rig import RiggedMeshData


def _pad4(buf: bytearray) -> None:
    while len(buf) % 4 != 0:
        buf.append(0)


def _append_bytes(buf: bytearray, data: bytes) -> tuple[int, int]:
    _pad4(buf)
    offset = len(buf)
    buf.extend(data)
    return offset, len(data)


def export_rigged_glb(
    rigged: RiggedMeshData,
    animations: list[AnimationClip],
    output_path: Path,
) -> Path:
    """Export rigged + animated character as uncompressed binary glTF 2.0 (.glb)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bin_buf = bytearray()
    buffer_views: list[pygltflib.BufferView] = []
    accessors: list[pygltflib.Accessor] = []

    def add_accessor(
        arr: np.ndarray,
        component_type: int,
        acc_type: str,
        target: int | None = None,
        with_minmax: bool = False,
    ) -> int:
        raw = arr.tobytes()
        offset, length = _append_bytes(bin_buf, raw)
        bv_idx = len(buffer_views)
        buffer_views.append(
            pygltflib.BufferView(
                buffer=0,
                byteOffset=offset,
                byteLength=length,
                target=target,
            )
        )
        acc = pygltflib.Accessor(
            bufferView=bv_idx,
            byteOffset=0,
            componentType=component_type,
            count=int(arr.shape[0]),
            type=acc_type,
        )
        if with_minmax:
            if arr.ndim == 1:
                acc.min = [float(arr.min())]
                acc.max = [float(arr.max())]
            else:
                acc.min = [float(x) for x in arr.min(axis=0)]
                acc.max = [float(x) for x in arr.max(axis=0)]
        acc_idx = len(accessors)
        accessors.append(acc)
        return acc_idx

    pos_acc = add_accessor(rigged.positions.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC3, pygltflib.ARRAY_BUFFER, with_minmax=True)
    norm_acc = add_accessor(rigged.normals.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC3, pygltflib.ARRAY_BUFFER)
    joints_acc = add_accessor(rigged.joints.astype(np.uint16), pygltflib.UNSIGNED_SHORT, pygltflib.VEC4, pygltflib.ARRAY_BUFFER)
    weights_acc = add_accessor(rigged.weights.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC4, pygltflib.ARRAY_BUFFER)
    ind_acc = add_accessor(rigged.indices.astype(np.uint32), pygltflib.UNSIGNED_INT, pygltflib.SCALAR, pygltflib.ELEMENT_ARRAY_BUFFER)

    attrs = pygltflib.Attributes(
        POSITION=pos_acc,
        NORMAL=norm_acc,
        JOINTS_0=joints_acc,
        WEIGHTS_0=weights_acc,
    )
    if rigged.uvs is not None:
        attrs.TEXCOORD_0 = add_accessor(rigged.uvs.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC2, pygltflib.ARRAY_BUFFER)
    if rigged.colors is not None:
        attrs.COLOR_0 = add_accessor(rigged.colors.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC4, pygltflib.ARRAY_BUFFER)

    # Material (embedded PNG texture or clean flat-shaded PBR)
    images: list[pygltflib.Image] = []
    textures: list[pygltflib.Texture] = []
    pbr = pygltflib.PbrMetallicRoughness(
        baseColorFactor=[1.0, 1.0, 1.0, 1.0],
        metallicFactor=0.0,
        roughnessFactor=0.85,
    )
    if rigged.texture_png:
        tex_off, tex_len = _append_bytes(bin_buf, rigged.texture_png)
        tex_bv = len(buffer_views)
        buffer_views.append(pygltflib.BufferView(buffer=0, byteOffset=tex_off, byteLength=tex_len))
        images.append(pygltflib.Image(bufferView=tex_bv, mimeType="image/png"))
        textures.append(pygltflib.Texture(source=0))
        pbr.baseColorTexture = pygltflib.TextureInfo(index=0)

    materials = [pygltflib.Material(name="LowPolyMat", pbrMetallicRoughness=pbr, doubleSided=True)]
    meshes = [
        pygltflib.Mesh(
            name="LowPolyCharacterMesh",
            primitives=[pygltflib.Primitive(attributes=attrs, indices=ind_acc, material=0)],
        )
    ]

    # Build node tree:
    # Node 0: CharacterRoot
    # Node 1: MeshNode (mesh=0, skin=0)
    # Nodes 2 .. 2+B-1: Bone nodes
    bone_offset = 2
    nodes: list[pygltflib.Node] = [
        pygltflib.Node(name="CharacterRoot", children=[1, bone_offset]),
        pygltflib.Node(name="CharacterBody", mesh=0, skin=0),
    ]

    children_map: dict[int, list[int]] = {i: [] for i in range(len(rigged.bones))}
    for bi, b in enumerate(rigged.bones):
        if b.parent is not None:
            children_map[b.parent].append(bone_offset + bi)

    inv_bind_mats = np.zeros((len(rigged.bones), 4, 4), dtype=np.float32)
    for bi, b in enumerate(rigged.bones):
        if b.parent is None:
            rel = b.head
        else:
            rel = b.head - rigged.bones[b.parent].head
        nodes.append(
            pygltflib.Node(
                name=b.name,
                translation=[float(rel[0]), float(rel[1]), float(rel[2])],
                rotation=[0.0, 0.0, 0.0, 1.0],
                children=children_map[bi] if children_map[bi] else None,
            )
        )
        # Inverse bind matrix (column-major for glTF -> transpose of row-major translation(-head))
        m = np.eye(4, dtype=np.float32)
        m[0, 3] = -float(b.head[0])
        m[1, 3] = -float(b.head[1])
        m[2, 3] = -float(b.head[2])
        inv_bind_mats[bi] = m.T

    ibm_acc = add_accessor(inv_bind_mats, pygltflib.FLOAT, pygltflib.MAT4)
    joint_node_indices = [bone_offset + i for i in range(len(rigged.bones))]
    skins = [
        pygltflib.Skin(
            name="HumanoidSkeleton",
            inverseBindMatrices=ibm_acc,
            skeleton=bone_offset,
            joints=joint_node_indices,
        )
    ]

    # Animations
    gltf_anims: list[pygltflib.Animation] = []
    for clip in animations:
        samplers: list[pygltflib.AnimationSampler] = []
        channels: list[pygltflib.AnimationChannel] = []
        for track in clip.tracks:
            target_node = bone_offset + track.bone_index
            time_acc = add_accessor(track.times.astype(np.float32), pygltflib.FLOAT, pygltflib.SCALAR, with_minmax=True)
            if track.rotations is not None:
                rot_acc = add_accessor(track.rotations.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC4)
                s_idx = len(samplers)
                samplers.append(pygltflib.AnimationSampler(input=time_acc, output=rot_acc, interpolation="LINEAR"))
                channels.append(
                    pygltflib.AnimationChannel(
                        sampler=s_idx,
                        target=pygltflib.AnimationChannelTarget(node=target_node, path="rotation"),
                    )
                )
            if track.translations is not None:
                tr_acc = add_accessor(track.translations.astype(np.float32), pygltflib.FLOAT, pygltflib.VEC3)
                s_idx = len(samplers)
                samplers.append(pygltflib.AnimationSampler(input=time_acc, output=tr_acc, interpolation="LINEAR"))
                channels.append(
                    pygltflib.AnimationChannel(
                        sampler=s_idx,
                        target=pygltflib.AnimationChannelTarget(node=target_node, path="translation"),
                    )
                )
        gltf_anims.append(pygltflib.Animation(name=clip.name, samplers=samplers, channels=channels))

    _pad4(bin_buf)
    gltf = pygltflib.GLTF2(
        asset=pygltflib.Asset(version="2.0", generator="LowPolyCharacterCreator/1.0"),
        scene=0,
        scenes=[pygltflib.Scene(nodes=[0])],
        nodes=nodes,
        meshes=meshes,
        materials=materials,
        images=images,
        textures=textures,
        skins=skins,
        animations=gltf_anims,
        buffers=[pygltflib.Buffer(byteLength=len(bin_buf))],
        bufferViews=buffer_views,
        accessors=accessors,
    )
    gltf.set_binary_blob(bytes(bin_buf))
    gltf.save_binary(str(output_path))
    return output_path


def validate_glb(glb_path: Path) -> dict[str, Any]:
    """Verify GLB binary integrity, uncompressed format, skeleton joints, and Idle/Walk animations."""
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError("GLB file is too small.")
    magic, version, length = struct.unpack("<4sII", raw[:12])
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Invalid GLB header: magic={magic!r}, version={version}")
    if length != len(raw):
        raise ValueError(f"GLB length mismatch: header={length}, actual={len(raw)}")

    json_len, json_type = struct.unpack("<II", raw[12:20])
    if json_type != 0x4E4F534A:
        raise ValueError("First GLB chunk is not JSON.")
    meta = json.loads(raw[20:20 + json_len].decode("utf-8"))

    extensions = meta.get("extensionsRequired", []) + meta.get("extensionsUsed", [])
    if any("draco" in e.lower() or "meshopt" in e.lower() for e in extensions):
        raise ValueError(f"GLB must be uncompressed for Godot compatibility, found extensions={extensions}")

    meshes = meta.get("meshes", [])
    prim = meshes[0]["primitives"][0]
    attrs = prim["attributes"]
    pos_count = meta["accessors"][attrs["POSITION"]]["count"]
    ind_count = meta["accessors"][prim["indices"]]["count"]
    anim_names = [a.get("name") for a in meta.get("animations", [])]
    skins = meta.get("skins", [])
    joint_count = len(skins[0].get("joints", [])) if skins else 0

    return {
        "valid": True,
        "file_size_bytes": len(raw),
        "uncompressed": True,
        "vertices": pos_count,
        "triangles": ind_count // 3,
        "bones": joint_count,
        "animations": anim_names,
        "has_skin_weights": "JOINTS_0" in attrs and "WEIGHTS_0" in attrs,
        "godot_ready": joint_count >= 15 and "Idle" in anim_names and "Walk" in anim_names,
    }
